#!/usr/bin/env python3
"""Deterministic compiler and generation manager for Codex model catalogs."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
GENERATIONS = ".catalog-generations"
POINTER = "catalog.current"
POINTER_HINT = "catalog.current.target"
FILES = ("catalog.source.json", "catalog.base.json", "catalog.improved.json", "catalog.applicability.json")
MODEL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
GENERATION_ID = re.compile(r"^[0-9a-f]{64}$")
ALLOWED_VERSIONS = {"v1", "v2"}

MODEL_FIELD_TYPES = {
    "slug": str, "display_name": str, "description": str, "comp_hash": str,
    "context_window": int,
    "max_context_window": int, "effective_context_window_percent": int,
    "default_reasoning_level": str, "default_reasoning_summary": str,
    "default_verbosity": str, "supported_reasoning_levels": list,
    "supports_reasoning_effort_updates": bool, "support_verbosity": bool,
    "supported_in_api": bool, "visibility": str, "shell_type": str,
    "apply_patch_tool_type": str, "base_instructions": str,
    "model_messages": dict,
    "priority": int, "service_tiers": list,
    "additional_speed_tiers": list, "input_modalities": list,
    "experimental_supported_tools": list, "truncation_policy": dict,
    "include_apps_usage_instructions": bool,
    "include_plugin_usage_instructions": bool,
    "include_skills_usage_instructions": bool, "supports_experimental_context": bool,
    "supports_image_detail_original": bool, "supports_search_tool": bool,
    "node_repl_auto_review_required": bool, "node_repl_disabled": bool,
    "use_responses_lite": bool, "web_search_tool_type": str,
}
OPTIONAL_MODEL_FIELD_TYPES = {
    "availability_nux": (dict, type(None)), "default_service_tier": str,
    "model_specialty": str, "multi_agent_reasoning_effort": str,
    "multi_agent_version": str, "tool_mode": str, "upgrade": (dict, type(None)),
}


class CatalogError(Exception):
    """An actionable, user-facing catalog error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.details = details or {}


def canonical_json(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError("cannot read valid JSON from {}: {}".format(path, exc))


def load_yaml(path: Path) -> Any:
    # Authored .yaml files use the JSON-compatible subset of YAML 1.2 so the
    # product has no runtime package dependencies.
    return load_json(path)


def catalog_models(catalog: Any) -> List[Dict[str, Any]]:
    if not isinstance(catalog, dict) or not isinstance(catalog.get("models"), list):
        raise CatalogError("catalog root must contain the bundled CLI's models array")
    models = catalog["models"]
    seen = set()
    for model in models:
        if not isinstance(model, dict):
            raise CatalogError("each catalog model must be an object")
        for field, expected_type in MODEL_FIELD_TYPES.items():
            if field not in model or not isinstance(model[field], expected_type) or (expected_type is int and isinstance(model[field], bool)):
                raise CatalogError("catalog model requires {} with type {}".format(field, expected_type.__name__))
        for field, expected_type in OPTIONAL_MODEL_FIELD_TYPES.items():
            if field in model and not isinstance(model[field], expected_type):
                raise CatalogError("catalog model field {} has invalid type".format(field))
        if not MODEL_ID.fullmatch(model["slug"]):
            raise CatalogError("each catalog model must have a valid string slug")
        if model["slug"] in seen:
            raise CatalogError("duplicate model slug: {}".format(model["slug"]))
        seen.add(model["slug"])
    return models


def config_data(root: Path) -> Dict[str, Any]:
    config = load_yaml(root / "config/catalog.yaml")
    if not isinstance(config, dict) or config.get("schema_version") != 1:
        raise CatalogError("config/catalog.yaml must use schema_version 1")
    versions = config.get("model_versions")
    if not isinstance(versions, dict):
        raise CatalogError("model_versions must be a mapping")
    for model_id, version in versions.items():
        if not isinstance(model_id, str) or not MODEL_ID.fullmatch(model_id) or version not in ALLOWED_VERSIONS:
            raise CatalogError("invalid model version choice: {}={!r}".format(model_id, version))
    instructions = config.get("instructions")
    if not isinstance(instructions, list):
        raise CatalogError("instructions must be a list")
    ids = set()
    for item in instructions:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in ("id", "field", "anchor", "file")):
            raise CatalogError("each instruction needs string id, field, anchor, and file")
        if item["id"] in ids:
            raise CatalogError("duplicate instruction id: {}".format(item["id"]))
        ids.add(item["id"])
        if not item["field"].startswith("model_messages."):
            raise CatalogError("unsupported instruction field for {}".format(item["id"]))
        relative_file = Path(item["file"])
        instructions_dir = (root / "instructions").resolve()
        configured_path = instructions_dir / item["file"]
        body_path = configured_path.resolve()
        if relative_file.is_absolute() or ".." in relative_file.parts or configured_path.suffix != ".md" or instructions_dir not in body_path.parents or configured_path.is_symlink():
            raise CatalogError("invalid instruction path: {}".format(item["file"]))
        if not body_path.is_file():
            raise CatalogError("missing instruction file for {}: {}".format(item["id"], body_path))
        if not body_path.read_text(encoding="utf-8").strip():
            raise CatalogError("instruction body is empty: {}".format(item["id"]))
    return config


def source_fingerprint(source_bytes: bytes) -> str:
    return hashlib.sha256(source_bytes).hexdigest()


def rebase_records(root: Path) -> Dict[str, Any]:
    data = load_yaml(root / "config/rebased-anchors.yaml")
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("records"), list):
        raise CatalogError("config/rebased-anchors.yaml must contain schema_version 1 and records")
    exclusions = data.get("exclusions", [])
    if not isinstance(exclusions, list):
        raise CatalogError("rebase exclusions must be a list")
    seen = set()
    for record in data["records"]:
        fields = ("instruction_id", "field", "model_id", "source_fingerprint", "accepted_anchor", "anchor_sha256", "replacement")
        if not isinstance(record, dict) or not all(isinstance(record.get(k), str) for k in fields):
            raise CatalogError("each rebase record must include exact instruction, field, model, fingerprint, anchor, digest, and replacement")
        key = (record["instruction_id"], record["model_id"], record["field"])
        if key in seen:
            raise CatalogError("duplicate rebase scope: {}".format(key))
        seen.add(key)
        if not MODEL_ID.fullmatch(record["model_id"]):
            raise CatalogError("invalid model id in rebase record: {}".format(record["model_id"]))
        if record["anchor_sha256"] != source_fingerprint(record["accepted_anchor"].encode("utf-8")):
            raise CatalogError("accepted anchor digest mismatch for {}".format(record["instruction_id"]))
    excluded = set()
    for exclusion in exclusions:
        fields = ("instruction_id", "field", "model_id", "source_fingerprint", "reason")
        if not isinstance(exclusion, dict) or not all(isinstance(exclusion.get(k), str) and exclusion[k].strip() for k in fields):
            raise CatalogError("each rebase exclusion needs an exact instruction, field, model, and reason")
        key = (exclusion["instruction_id"], exclusion["model_id"], exclusion["field"])
        if key in excluded or key in seen:
            raise CatalogError("duplicate or accepted rebase exclusion scope: {}".format(key))
        excluded.add(key)
        if not MODEL_ID.fullmatch(exclusion["model_id"]):
            raise CatalogError("invalid model id in rebase exclusion: {}".format(exclusion["model_id"]))
    return data


def nested_text(model: Dict[str, Any], field: str) -> Optional[str]:
    value: Any = model
    for part in field.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value if isinstance(value, str) else None


def assign_nested(model: Dict[str, Any], field: str, replacement: str) -> None:
    parts = field.split(".")
    value: Any = model
    for part in parts[:-1]:
        if not isinstance(value, dict) or part not in value:
            raise CatalogError("target field is absent: {}".format(field))
        value = value[part]
    if not isinstance(value, dict) or not isinstance(value.get(parts[-1]), str):
        raise CatalogError("target field is not a string: {}".format(field))
    value[parts[-1]] = replacement


def build(root: Path, source_bytes: bytes) -> Tuple[bytes, bytes, bytes, bytes]:
    try:
        source_catalog = json.loads(source_bytes.decode("utf-8"))
        source_models = catalog_models(source_catalog)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError("source snapshot is not valid UTF-8 JSON: {}".format(exc))
    cfg = config_data(root)
    rebase_data = rebase_records(root)
    records = rebase_data["records"]
    exclusions = rebase_data.get("exclusions", [])
    fingerprint = source_fingerprint(source_bytes)
    base = copy.deepcopy(source_catalog)
    improved = copy.deepcopy(source_catalog)
    improved_models = catalog_models(improved)
    by_id = {model["slug"]: model for model in improved_models}
    instruction_by_id = {item["id"]: item for item in cfg["instructions"]}
    for record in records:
        instruction = instruction_by_id.get(record["instruction_id"])
        if instruction is None or instruction["field"] != record["field"]:
            raise CatalogError("rebase record has unknown or broadened instruction/field scope: {}".format(record["instruction_id"]))
        if record["model_id"] not in by_id:
            raise CatalogError("rebase record model is absent from source: {}".format(record["model_id"]))
        expected_body = (root / "instructions" / instruction["file"]).read_text(encoding="utf-8").rstrip("\n")
        if record["replacement"] != expected_body:
            raise CatalogError("rebase record replacement differs from pinned Markdown body: {}".format(record["instruction_id"]))
    exclusion_map = {}
    for exclusion in exclusions:
        if exclusion["source_fingerprint"] != fingerprint:
            raise CatalogError("rebase exclusion source fingerprint changed: {} {}".format(exclusion["instruction_id"], exclusion["model_id"]))
        instruction = instruction_by_id.get(exclusion["instruction_id"])
        if instruction is None or instruction["field"] != exclusion["field"]:
            raise CatalogError("rebase exclusion has unknown or broadened instruction/field scope: {}".format(exclusion["instruction_id"]))
        model = by_id.get(exclusion["model_id"])
        if model is None:
            raise CatalogError("rebase exclusion model is absent from source: {}".format(exclusion["model_id"]))
        current = nested_text(model, exclusion["field"])
        if current is None or current.count(instruction["anchor"]) != 0:
            raise CatalogError("rebase exclusion target is absent or has regained its exact anchor: {} {} {}".format(exclusion["instruction_id"], exclusion["model_id"], exclusion["field"]))
        exclusion_map[(exclusion["instruction_id"], exclusion["model_id"], exclusion["field"])] = exclusion
    for model_id, version in cfg["model_versions"].items():
        if model_id not in by_id:
            raise CatalogError("configured model id is absent from source: {}".format(model_id))
        by_id[model_id]["multi_agent_version"] = version

    instructions_report = []
    conflicts = []
    record_map = {(r["instruction_id"], r["model_id"], r["field"]): r for r in records}
    for instruction in cfg["instructions"]:
        instruction_id, field = instruction["id"], instruction["field"]
        body = (root / "instructions" / instruction["file"]).read_text(encoding="utf-8").rstrip("\n")
        matched, applied, skipped = [], [], []
        if not instruction.get("enabled", True):
            instructions_report.append({"id": instruction_id, "field": field, "matched_model_ids": [], "applied_model_ids": [], "skipped": [{"model_id": "*", "reason": "disabled"}]})
            continue
        global_anchor_matches = sum(
            text.count(instruction["anchor"])
            for text in (nested_text(model, field) for model in improved_models)
            if text is not None
        )
        for model in improved_models:
            model_id = model["slug"]
            rec = record_map.get((instruction_id, model_id, field))
            if rec is not None and (rec["source_fingerprint"] != fingerprint or rec["replacement"] != body or rec["anchor_sha256"] != source_fingerprint(rec["accepted_anchor"].encode("utf-8"))):
                conflicts.append({"instruction_id": instruction_id, "model_id": model_id, "reason": "accepted rebase fingerprint or pinned replacement mismatch"})
                continue
            current = nested_text(model, field)
            if current is None:
                if rec is not None:
                    conflicts.append({"instruction_id": instruction_id, "model_id": model_id, "reason": "accepted rebase target field is missing or is not a string"})
                    continue
                skipped.append({"model_id": model_id, "reason": "target field missing or not a string"})
                continue
            count = current.count(instruction["anchor"])
            if count:
                matched.append(model_id)
                if rec is not None:
                    conflicts.append({"instruction_id": instruction_id, "model_id": model_id, "reason": "original anchor reappeared after the accepted source fingerprint"})
                    continue
                if count != 1:
                    conflicts.append({"instruction_id": instruction_id, "model_id": model_id, "reason": "literal anchor occurs {} times".format(count)})
                    continue
                assign_nested(model, field, current.replace(instruction["anchor"], body, 1))
                applied.append(model_id)
                continue
            if rec is None:
                exclusion = exclusion_map.get((instruction_id, model_id, field))
                if exclusion is not None:
                    skipped.append({"model_id": model_id, "reason": exclusion["reason"]})
                    continue
                if global_anchor_matches == 0:
                    conflicts.append({"instruction_id": instruction_id, "model_id": model_id, "field": field, "current_text": current, "reason": "no exact anchor in catalog; skill-mediated scoped rebase required"})
                else:
                    skipped.append({"model_id": model_id, "reason": "exact anchor not present for this model"})
                continue
            if current.count(rec["accepted_anchor"]) != 1:
                conflicts.append({"instruction_id": instruction_id, "model_id": model_id, "reason": "accepted rebase target text changed or is not unique"})
                continue
            assign_nested(model, field, current.replace(rec["accepted_anchor"], body, 1))
            matched.append(model_id)
            applied.append(model_id)
        instructions_report.append({"id": instruction_id, "field": field, "matched_model_ids": matched, "applied_model_ids": applied, "skipped": skipped})
    if conflicts:
        raise CatalogError("instruction conflicts require a reviewed skill-mediated rebase", {"conflicts": conflicts})
    applicability = {
        "schema_version": 1,
        "source_fingerprint": fingerprint,
        "source_model_count": len(source_models),
        "instructions": instructions_report,
    }
    return source_bytes, canonical_json(base), canonical_json(improved), canonical_json(applicability)


def validate_generation(directory: Path, expected_id: Optional[str] = None) -> None:
    contents = {}
    for name in FILES:
        path = directory / name
        if not path.is_file():
            raise CatalogError("generation missing {}".format(name))
        contents[name] = path.read_bytes()
    try:
        source = json.loads(contents["catalog.source.json"].decode("utf-8"))
        base = json.loads(contents["catalog.base.json"].decode("utf-8"))
        improved = json.loads(contents["catalog.improved.json"].decode("utf-8"))
        report = json.loads(contents["catalog.applicability.json"].decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError("generation contains invalid JSON: {}".format(exc))
    source_models = catalog_models(source)
    catalog_models(base)
    catalog_models(improved)
    if not isinstance(report, dict) or report.get("schema_version") != 1 or report.get("source_fingerprint") != source_fingerprint(contents["catalog.source.json"]) or not isinstance(report.get("source_model_count"), int) or isinstance(report.get("source_model_count"), bool) or report["source_model_count"] != len(source_models) or not isinstance(report.get("instructions"), list):
        raise CatalogError("invalid applicability report metadata")
    instruction_ids = set()
    for row in report["instructions"]:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("field"), str) or not isinstance(row.get("matched_model_ids"), list) or not isinstance(row.get("applied_model_ids"), list) or not isinstance(row.get("skipped"), list):
            raise CatalogError("invalid applicability instruction row")
        if row["id"] in instruction_ids:
            raise CatalogError("duplicate applicability instruction ID")
        instruction_ids.add(row["id"])
        if any(not isinstance(value, str) for value in row["matched_model_ids"] + row["applied_model_ids"]) or not set(row["applied_model_ids"]).issubset(row["matched_model_ids"]):
            raise CatalogError("invalid applicability instruction model IDs")
        if any(not isinstance(item, dict) or not isinstance(item.get("model_id"), str) or not isinstance(item.get("reason"), str) or not item["reason"] for item in row["skipped"]):
            raise CatalogError("invalid applicability skipped row")
    if expected_id is not None and (not GENERATION_ID.fullmatch(expected_id) or generation_id(contents) != expected_id):
        raise CatalogError("generation ID does not match its four-file content address")


def generation_id(contents: Dict[str, bytes]) -> str:
    manifest = {"schema_version": 1, "files": [{"name": name, "sha256": source_fingerprint(contents[name])} for name in FILES]}
    return source_fingerprint(canonical_json(manifest))


def fsync_dir(path: Path) -> None:
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def resolved_generation(root: Path) -> Path:
    pointer = root / POINTER
    if not pointer.is_symlink():
        hint_path = root / POINTER_HINT
        if pointer.exists() or not hint_path.is_file() or hint_path.is_symlink():
            raise CatalogError("catalog.current is missing or is not a relative symlink; run sync --import first")
        raw_target = hint_path.read_text(encoding="utf-8").strip()
        target = _generation_target(root, raw_target)
        validate_generation(target, target.name)
        temporary = root / (".catalog.current-" + str(os.getpid()))
        os.symlink(raw_target, str(temporary))
        try:
            os.replace(str(temporary), str(pointer))
        except OSError as exc:
            raise CatalogError("cannot restore catalog.current from its validated hint: {}".format(exc))
        finally:
            if temporary.is_symlink():
                temporary.unlink()
        try:
            fsync_dir(root)
        except OSError as exc:
            raise CatalogError("indeterminate pointer restoration after symlink replacement: {}; validate catalog.current again".format(exc))
    raw_target = os.readlink(str(pointer))
    target = _generation_target(root, raw_target)
    validate_generation(target, target.name)
    return target


def _generation_target(root: Path, raw_target: str) -> Path:
    if os.path.isabs(raw_target):
        raise CatalogError("catalog.current must use a relative target")
    try:
        target = (root / raw_target).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise CatalogError("catalog.current target cannot resolve inside .catalog-generations: {}".format(exc))
    generations = (root / GENERATIONS).resolve()
    if generations not in target.parents or not target.is_dir() or target.parent != generations or not GENERATION_ID.fullmatch(target.name):
        raise CatalogError("catalog.current does not resolve inside .catalog-generations")
    if raw_target != os.path.join(GENERATIONS, target.name):
        raise CatalogError("catalog.current target must name one generation directly")
    return target


def _write_pointer_hint(root: Path, raw_target: str) -> None:
    hint = root / POINTER_HINT
    contents = (raw_target + "\n").encode("utf-8")
    if not hint.is_file() or hint.is_symlink() or hint.read_bytes() != contents:
        atomic_write(hint, contents)


def _sync_pointer_hint(root: Path) -> str:
    pointer = root / POINTER
    for _ in range(3):
        raw_target = os.readlink(str(pointer))
        target = _generation_target(root, raw_target)
        validate_generation(target, target.name)
        _write_pointer_hint(root, raw_target)
        if os.readlink(str(pointer)) == raw_target:
            return raw_target
    raise CatalogError("catalog.current changed repeatedly while synchronizing its pointer hint")


def _sync_committed_pointer_hint(root: Path) -> str:
    try:
        raw_target = _sync_pointer_hint(root)
        fsync_dir(root)
        return raw_target
    except (OSError, CatalogError) as exc:
        raise CatalogError("indeterminate commit after pointer replacement: {}; inspect catalog.current and validate its generation".format(exc))


def commit_generation(root: Path, contents: Dict[str, bytes]) -> Dict[str, Any]:
    gen_id = generation_id(contents)
    generations = root / GENERATIONS
    generations.mkdir(exist_ok=True)
    final = generations / gen_id
    if final.exists():
        for name in FILES:
            if (final / name).read_bytes() != contents[name]:
                raise CatalogError("content-address collision or damaged generation {}".format(gen_id))
    else:
        staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=str(generations)))
        try:
            for name in FILES:
                path = staging / name
                with path.open("wb") as handle:
                    handle.write(contents[name])
                    handle.flush()
                    os.fsync(handle.fileno())
            validate_generation(staging, gen_id)
            fsync_dir(staging)
            os.rename(str(staging), str(final))
            fsync_dir(generations)
        except Exception:
            shutil.rmtree(str(staging), ignore_errors=True)
            raise
    pointer = root / POINTER
    current_id = None
    if pointer.is_symlink():
        current_id = resolved_generation(root).name
        if current_id != gen_id:
            try:
                current_target = _sync_pointer_hint(root)
                fsync_dir(root)
                current_id = Path(current_target).name
            except (OSError, CatalogError) as exc:
                raise CatalogError("cannot synchronize current pointer hint before generation replacement: {}".format(exc))
    if current_id == gen_id:
        raw_target = _sync_committed_pointer_hint(root)
        return {"status": "unchanged", "generation": gen_id, "pointer": raw_target}
    temporary = root / (".catalog.current-" + str(os.getpid()))
    try:
        if temporary.exists() or temporary.is_symlink():
            temporary.unlink()
        os.symlink(os.path.join(GENERATIONS, gen_id), str(temporary))
        os.replace(str(temporary), str(pointer))
    except OSError as exc:
        raise CatalogError("cannot replace catalog.current: {}".format(exc))
    finally:
        if temporary.is_symlink():
            temporary.unlink()
    raw_target = _sync_committed_pointer_hint(root)
    return {"status": "updated", "generation": gen_id, "pointer": raw_target}


def compile_and_commit(root: Path, source_bytes: bytes) -> Dict[str, Any]:
    names = build(root, source_bytes)
    contents = dict(zip(FILES, names))
    return commit_generation(root, contents)


def sync(root: Path, do_import: bool) -> Dict[str, Any]:
    if do_import:
        try:
            proc = subprocess.run([os.environ.get("CATALOG_CONTROL_CODEX", "codex"), "debug", "models", "--bundled"], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except (OSError, subprocess.CalledProcessError) as exc:
            detail = getattr(exc, "stderr", b"")
            raise CatalogError("Codex bundled export failed: {} {}".format(exc, detail.decode("utf-8", "replace") if isinstance(detail, bytes) else detail))
        source_bytes = proc.stdout
    else:
        source_bytes = (resolved_generation(root) / "catalog.source.json").read_bytes()
    try:
        return compile_and_commit(root, source_bytes)
    except CatalogError as exc:
        details = {
            "source_fingerprint": source_fingerprint(source_bytes),
            "source_bytes": len(source_bytes),
            "imported": do_import,
        }
        details.update(exc.details)
        raise CatalogError(str(exc), details)


def edit_version(root: Path, model_id: str, version: str) -> None:
    if not MODEL_ID.fullmatch(model_id) or version not in ALLOWED_VERSIONS:
        raise CatalogError("usage: set-version MODEL_ID v1|v2")
    cfg = config_data(root)
    source_models = catalog_models(load_json(resolved_generation(root) / "catalog.source.json"))
    if model_id not in {model["slug"] for model in source_models}:
        raise CatalogError("model id is absent from source: {}".format(model_id))
    cfg["model_versions"][model_id] = version
    path = root / "config/catalog.yaml"
    atomic_write(path, canonical_json(cfg))


def atomic_write(path: Path, data: bytes) -> None:
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, str(path))
        fsync_dir(path.parent)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="catalog-control", description="Deterministic Codex catalog compiler. Per-model V1/V2 metadata is experimental.")
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    sync_parser = commands.add_parser("sync", help="rebuild from the current source snapshot")
    sync_parser.add_argument("--import", dest="do_import", action="store_true", help="refresh source with codex debug models --bundled")
    commands.add_parser("validate", help="validate authored config and the current generation")
    commands.add_parser("models", help="list model IDs and experimental catalog V1/V2 values")
    set_parser = commands.add_parser("set-version", help="set one model's experimental catalog version")
    set_parser.add_argument("model_id")
    set_parser.add_argument("version", choices=sorted(ALLOWED_VERSIONS))
    commands.add_parser("instructions", help="list stable instruction IDs and Markdown bodies")
    commands.add_parser("applicability", help="show the current generation's applicability report")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "sync":
            print(json.dumps(sync(root, args.do_import), sort_keys=True))
        elif args.command == "validate":
            config_data(root)
            rebase_records(root)
            directory = resolved_generation(root)
            print(json.dumps({"valid": True, "generation": directory.name}, sort_keys=True))
        elif args.command == "models":
            directory = resolved_generation(root)
            for model in catalog_models(load_json(directory / "catalog.improved.json")):
                print("{}\t{}\t(experimental catalog metadata)".format(model["slug"], model.get("multi_agent_version", "unset")))
        elif args.command == "set-version":
            edit_version(root, args.model_id, args.version)
            print("{}={}; run sync to compile".format(args.model_id, args.version))
        elif args.command == "instructions":
            for item in config_data(root)["instructions"]:
                body = (root / "instructions" / item["file"]).read_text(encoding="utf-8").rstrip()
                print("{}\t{}\n{}\n".format(item["id"], item["field"], body))
        elif args.command == "applicability":
            print(json.dumps(load_json(resolved_generation(root) / "catalog.applicability.json"), indent=2, sort_keys=True))
        return 0
    except (CatalogError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        payload = {"error": str(exc)}
        if isinstance(exc, CatalogError):
            payload.update(exc.details)
        print(json.dumps(payload, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
