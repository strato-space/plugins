# strato-space/plugins

Single plugin marketplace aggregating Valeriy's plugin and skill repositories for **ZCode**, **Claude Code**, **Codex CLI** and **GJC**. Hermes Agent installs the portable package directly from its GitHub repository.

## Plugins

| Plugin | Repo | What you get |
|---|---|---|
| `oh-my-zcode` | [iqdoctor/oh-my-zcode](https://github.com/iqdoctor/oh-my-zcode) | 30 role agents (incl. quality-gate trio architect/critic/logic) + 9 workflow skills, ported from oh-my-codex |
| `skalar-adler` | [iqdoctor/skalar-adler](https://github.com/iqdoctor/skalar-adler) | SKALAR x Adler analysis lenses: literature, university, school (age modes 10/12) |
| `greek-scholastic` | [strato-space/greek-scholastic](https://github.com/strato-space/greek-scholastic) | Ontology-first critique skill (definitions → ontology → logic → modality) |
| `logika` | [iqdoctor/logika](https://github.com/iqdoctor/logika) | Classical formal logic (Chelpanov): review and argument-fixing modes |
| `oraculo-manual` | [iqdoctor/oraculo-manual](https://github.com/iqdoctor/oraculo-manual) | Gracián, *Art of Worldly Wisdom* (1647): 300 maxims by number, title or theme |
| `codex-session-scout` | [strato-space/codex-session-scout](https://github.com/strato-space/codex-session-scout) | Codex session history inspection, recovery and handoff skills |
| `catalog-control` | [iqdoctor/codex-model-catalog-manager](https://github.com/iqdoctor/codex-model-catalog-manager) | Inspect and build Codex model catalogs; manage per-model V1/V2 metadata and review instruction sources (Codex CLI, Claude Code, ZCode, GJC, Hermes Agent) |

All skills load namespaced as `<plugin>:<skill>` — no cross-plugin name collisions.

## Install (one marketplace)

**ZCode**: Plugin Marketplace → Add → Add Plugin Marketplace → paste this repository (`strato-space/plugins`) → install individual plugins from the list.

**Claude Code**: `/plugin marketplace add strato-space/plugins` (reads `.claude-plugin/marketplace.json`), then `/plugin install <name>`.

**Codex CLI**: `codex plugin marketplace add strato-space/plugins` (manifest at `.agents/plugins/marketplace.json`).

**Hermes Agent**: install the Portable Agent Plugins v1 package directly from its repository, then enable it:

```sh
hermes plugins install strato-space/plugins/hermes/catalog-control --no-enable
hermes plugins enable catalog-control
```

Hermes installs the isolated package subdirectory. Its reviewed discovery catalog is maintained separately in the Hermes Agent repository.

**GJC**: GJC reads `.claude-plugin/marketplace.json`. Register the catalog and
install the plugins you want:

```sh
gjc plugin marketplace add strato-space/plugins
gjc plugin install greek-scholastic@strato-space-plugins
gjc plugin list
```

By default, GJC stores the catalog in `~/.gjc/marketplaces.json` and installed
plugins under `~/.gjc/plugins/`. A separate `GJC_CODING_AGENT_DIR` alone does
not isolate the marketplace. For a separate instance, set the same
`GJC_CONFIG_DIR` for installation and for the running GJC process. For
little-gajae, use `GJC_CONFIG_DIR=.little-gajae-gjc` and
`GJC_CODING_AGENT_DIR=/Users/vp/agents/little-gajae/broker/agent` when running
the commands. Set `GJC_CONFIG_DIR=.little-gajae-gjc` in its
`broker.env` before a controlled broker restart. Do not also install a standalone copy
of a marketplace skill.

## Updating

- **Composition change** (add/remove a plugin): update each host's manifest for plugins supported by that host, commit & push, then refresh each host. `oh-my-zcode` is ZCode-only and must be excluded from the Codex manifest:
  - ZCode: marketplace refresh in the Plugin Marketplace UI (local clone at `~/tools/plugins`; `git pull` there first).
  - Claude Code: `claude plugin marketplace update strato-space-plugins`.
  - Codex CLI: `codex plugin marketplace upgrade`.
  - GJC: `gjc plugin marketplace update strato-space-plugins`; upgrade installed
    plugins with `gjc plugin upgrade`.
- **Plugin content**: plugins are pulled from their configured Git sources by the refresh above; the ZCode loader applies new versions on next session start (reinstall the plugin if a skill/agent doesn't reappear — see openai/codex#22078).
- **Channel policy**: install skills/plugins via this marketplace only; do not also install the same skill through `npx skills` (`~/.agents/skills`) — that creates two diverging copies. Bare-name `$`-references keep working: plugin skills resolve under their bare names too.

## Notes

- Plugin manifests live in each referenced repository (`.zcode-plugin/`, `.claude-plugin/`, `.codex-plugin/`); this repo only aggregates them by Git source. ZCode checks `.zcode-plugin/plugin.json` first, then falls back to `.claude-plugin/plugin.json`. По-русски: «ZCode сначала ищет `.zcode-plugin/plugin.json`, а если его нет — использует Claude-совместимый `.claude-plugin/plugin.json`». GJC uses the Claude marketplace format for these plugins. Its native GJC bundles have a separate format.
- **Source formats differ per host**: Codex (verified on 0.181.0-alpha.22) and Claude Code resolve only explicit `{"source": "url", "url": "https://github.com/<owner>/<repo>.git"}` entries — Codex silently skips `github`-shorthand sources, and Claude clones `github` sources over SSH (fails without SSH keys). The root `marketplace.json` keeps `github` shorthand for ZCode, which handles it fine.
- `iqdoctor/rpa-skills` is **its own** skills marketplace (Claude/Codex formats) and is deliberately not nested here — add it separately if needed. Note: it bundles a Logika skill, which would duplicate the `logika` plugin listed here; as of 2026-12-26 it is intentionally left unregistered.
- `logika` points at [iqdoctor/logika](https://github.com/iqdoctor/logika), a fork of [EvilFreelancer/logika](https://github.com/EvilFreelancer/logika) — intentional while the PR to upstream is unmerged; switch the entry to upstream only after the PR lands.
- Private repositories are not listed: marketplace entries must resolve publicly.
