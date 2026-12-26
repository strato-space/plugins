# strato-space/plugins

Single plugin marketplace aggregating Valeriy's plugin and skill repositories for **ZCode**, **Claude Code** and **Codex CLI**. Add this ONE marketplace instead of adding each repository separately.

## Plugins

| Plugin | Repo | What you get |
|---|---|---|
| `oh-my-zcode` | [iqdoctor/oh-my-zcode](https://github.com/iqdoctor/oh-my-zcode) | 30 role agents (incl. quality-gate trio architect/critic/logic) + 9 workflow skills, ported from oh-my-codex |
| `skalar-adler` | [iqdoctor/skalar-adler](https://github.com/iqdoctor/skalar-adler) | SKALAR x Adler analysis lenses: literature, university, school (age modes 10/12) |
| `greek-scholastic` | [strato-space/greek-scholastic](https://github.com/strato-space/greek-scholastic) | Ontology-first critique skill (definitions → ontology → logic → modality) |
| `logika` | [iqdoctor/logika](https://github.com/iqdoctor/logika) | Classical formal logic (Chelpanov): review and argument-fixing modes |
| `oraculo-manual` | [iqdoctor/oraculo-manual](https://github.com/iqdoctor/oraculo-manual) | Gracián, *Art of Worldly Wisdom* (1647): 300 maxims by number, title or theme |
| `codex-session-scout` | [strato-space/codex-session-scout](https://github.com/strato-space/codex-session-scout) | Codex session history inspection, recovery and handoff skills |

All skills load namespaced as `<plugin>:<skill>` — no cross-plugin name collisions.

## Install (one marketplace)

**ZCode**: Plugin Marketplace → Add → Add Plugin Marketplace → paste this repository (`strato-space/plugins`) → install individual plugins from the list.

**Claude Code**: `/plugin marketplace add strato-space/plugins` (reads `.claude-plugin/marketplace.json`), then `/plugin install <name>`.

**Codex CLI**: the marketplace manifest lives at `.agents/plugins/marketplace.json`. Codex marketplace support for remote `github` sources follows the oh-my-codex manifest shape; if your Codex build only accepts local paths, `git clone` the plugin repos and register them as local marketplaces instead.

## Notes

- Plugin manifests live in each referenced repository (`.zcode-plugin/`, `.claude-plugin/`, `.codex-plugin/`); this repo only aggregates them by GitHub source.
- `iqdoctor/rpa-skills` is **its own** skills marketplace (Claude/Codex formats) and is deliberately not nested here — add it separately if needed.
- Private repositories are not listed: marketplace entries must resolve publicly.
