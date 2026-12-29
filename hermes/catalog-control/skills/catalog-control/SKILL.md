---
name: catalog-control
description: Inspect and maintain the project's deterministic Codex model catalog, per-model experimental V1/V2 metadata, and stable instruction records.
---

# Catalog Control

Use the bundled `bin/catalog-control` from the installed Hermes plugin directory. The package includes the CLI, authored configuration, patch records, and Markdown instruction sources.

If there is no imported catalog generation, `bin/catalog-control sync --import` is required first. Run it only when the user asks for an import; it requires Codex CLI and runs `codex debug models --bundled`. Import creates the local source/base/improved generation and pointer. The plugin has no lifecycle hooks.

## Inspect and build

- Run `bin/catalog-control models` to list IDs and current experimental catalog metadata.
- Run `bin/catalog-control instructions` to list stable IDs, exact target fields, and authored Markdown bodies.
- Run `bin/catalog-control applicability` to inspect the last generated match and skip report.
- Run `bin/catalog-control validate` to validate authored files and the current generation.
- Run `bin/catalog-control sync` to rebuild from the currently committed source snapshot. It does not call Codex or an LLM.
- Run `bin/catalog-control sync --import` only when the user asks to import the current bundled catalog. It runs `codex debug models --bundled` and preserves authored files.
- Run `bin/catalog-control set-version MODEL_ID v1|v2` for a user-directed per-model metadata change, then run `sync`.

## Resolve instruction drift

Each instruction ID is pinned to one exact JSON field, exact literal anchor, and Markdown replacement body. If the compiler reports drift, do not edit the generated catalog or broaden the match. Read the current exact field for each affected model and prepare a skill-mediated rebase proposal that keeps the instruction ID, field path, and model ID unchanged. Show the user the current anchor and proposed replacement diff. After the user accepts it, add one record per exact model scope to `config/rebased-anchors.yaml`:

```yaml
{"schema_version":1,"records":[{"instruction_id":"completion-outcome","field":"model_messages.persistent_instructions","model_id":"exact.model.id","source_fingerprint":"sha256-of-exact-catalog.source.json-bytes","accepted_anchor":"exact current anchor text","anchor_sha256":"sha256-of-accepted-anchor-utf8","replacement":"exact pinned Markdown body"}]}
```

The file uses the JSON-compatible subset of YAML 1.2. The CLI verifies the source fingerprint, exact field/model scope, unique anchor text, digest, and unchanged pinned Markdown body. A scope with no safe semantic rebase can be listed under `exclusions` with the same instruction ID, exact field, exact model ID, current source fingerprint, and a human-readable reason. Exclusions are validated against the source, appear as skipped model IDs in `catalog.applicability.json`, and apply only to that exact scope. Unlisted anchor drift remains a conflict. Run `sync`; if any check fails, the current generation remains active. Never claim that a catalog entry proves account availability.

## Runtime limits

`model_catalog_json` is a full catalog replacement. Per-model `multi_agent_version` is experimental and depends on the installed Codex build, enabled agents, feature defaults, account entitlements, and thread state. The global `features.multi_agent_v2` setting can override per-model catalog metadata; leave it unset for per-model experiments. Existing threads can retain a pinned runtime, so a new thread may be needed. This skill does not activate the user's local Codex configuration or delete files.
