# HANDOFF: plugins-only session (start here)

Session scope: ТОЛЬКО плагины — установка с маркетплейса vs `npx skills`, будущее установки плагинов, чистка дублей, приоритеты. Контекст обзорной сессии курса (edm) сюда не переносится — он в beads edm и STATUS.md.

## Текущее состояние (на 26.12.2026, всё запушено)

- Центральный маркетплейс: **strato-space/plugins** (публичный), локальный клон **~/tools/plugins**, зарегистрирован в `~/.zcode/cli/plugins/known_marketplaces.json` (id `strato-space-plugins`) + снапшот в `~/.zcode/cli/plugins/marketplaces/strato-space-plugins/marketplace.json`.
- Установлены и загружены динамически, без рестарта: **6/6** — oh-my-zcode 0.2.1 (корневой layout; 9 скиллов `oh-my-zcode:*`), skalar-adler (3), greek-scholastic, logika, oraculo-manual, codex-session-scout (5).
- Все 6 репо имеют три-хостовые манифесты + **канонический корневой `plugin.json`** (Agent Plugins schema, требование Codex; `.codex-plugin/` — fallback).
- Известное: Codex issue openai/codex#22078 (скиллы локального маркетплейса иногда не видны в свежей сессии) — лечится рестартом/переустановкой.

## Конфликт каналов: маркетплейс vs `npx skills update -g`

- Маркетплейс: скиллы **+ агенты + hooks**, namespaced `plugin:skill`; обновление — `git -C ~/tools/plugins pull` / `codex plugin marketplace upgrade` / UI refresh.
- `npx skills`: только SKILL.md-каталоги, **bare имена**, кладёт в `~/.agents/skills`; агентов/hooks не ставит.
- Ставить одно и то же обоими каналами = два расходящихся экземпляра.

## Дубли (bare в `~/.agents/skills` ↔ плагины) — 7 шт.

`greek-scholastic`, `codex-session-scout`, `close-session`, `new-omx-lane`, `recover-sessions-after-restart`, `resume-stalled-sessions`, `oraculo-manual`.

Bare-копии вне дублирования (оставить как есть): cua-driver, find-skills, orca-cli, orca-computer-use, orchestration, reverse-engineer-anything.

## Решения для принятия (в порядке приоритета)

1. **P1 — проверить named roles после рестарта ZCode**: `agents`-декларация oh-my-zcode (architect/critic/logic по имени). Если лоадер не поддерживает agents из плагина — cp-fallback: `mkdir -p ~/.zcode/agents && cp ~/tools/oh-my-zcode/agents/*.md ~/.zcode/agents/`.
2. **P2 — чистка дублей**: удалить 7 bare-каталогов выше из `~/.agents/skills` (плагинные копии становятся единственными). НЕ удалять: cua-driver, find-skills, orca-*, orchestration, reverse-engineer-anything. После удаления — рестарт, проверить листинг скиллов.
3. **P3 — три-хостовая проверка**: Codex CLI/Desktop `codex plugin marketplace add strato-space/plugins`; Claude Code `/plugin marketplace add ~/tools/plugins`.
4. **P4 — процесс обновления**: состав маркетплейса — `git -C ~/tools/plugins pull`; версии плагинов — через refresh лоадера; omx-дрейф — см. README oh-my-zcode (Upstream drift).

## Открытые вопросы к пользователю

- Удаление bare-дублей — подтверждение (они применяются его `$`-ссылками; после удаления ссылаться по namespaced-именам).
- Оставить ли `npx skills` вообще (для скиллов вне плагинов) или полностью перейти на маркетплейс.
- Судьба `rpa-skills` (свой отдельный маркетплейс) — добавить отдельным маркетплейсом или оставить как есть.

Пределы: состояние зафиксировано 26.12.2026; перед удалением дублей пересверить листинг `~/.agents/skills`.
