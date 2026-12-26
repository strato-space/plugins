# HANDOFF: plugins-only session (start here)

Session scope: ТОЛЬКО плагины — установка с маркетплейса vs `npx skills`, будущее установки плагинов, чистка дублей, приоритеты. Контекст обзорной сессии курса (edm) сюда не переносится — он в beads edm и STATUS.md.

## Текущее состояние (обновлено 26.12.2026, plugins-сессия №2)

- Центральный маркетплейс: **strato-space/plugins** (публичный), локальный клон **~/tools/plugins**, зарегистрирован в `~/.zcode/cli/plugins/known_marketplaces.json` (id `strato-space-plugins`) + снапшот в `~/.zcode/cli/plugins/marketplaces/strato-space-plugins/marketplace.json`.
- Установлены и загружены в ZCode: **6/6** — oh-my-zcode 0.2.1 (корневой layout; 30 агентов + 9 скиллов `oh-my-zcode:*`), skalar-adler (3), greek-scholastic, logika, oraculo-manual, codex-session-scout (5).
- Все 6 репо имеют три-хостовые манифесты + **канонический корневой `plugin.json`** (Agent Plugins schema; `.codex-plugin/` — fallback).
- Известное: Codex issue openai/codex#22078 (скиллы локального маркетплейса иногда не видны в свежей сессии) — лечится рестартом/переустановкой.

## Решения P1–P4 — все закрыты 26.12.2026

1. **P1 (named roles) ✅**: лоадер **поддерживает `agents/` из плагина** — все 30 агентов oh-my-zcode доступны и namespaced (`oh-my-zcode:architect`), и bare (`architect`), проверено в свежей сессии. Cp-fallback НЕ нужен (`~/.zcode/agents/` не существует).
2. **P2 (дубли) ✅**: 7 bare-дублей удалены из `~/.agents/skills` по подтверждению пользователя: greek-scholastic, codex-session-scout, close-session, new-omx-lane, recover-sessions-after-restart, resume-stalled-sessions, oraculo-manual. Остались только 6 уникальных: cua-driver, find-skills, orca-cli, orca-computer-use, orchestration, reverse-engineer-anything. Lockfile `~/.agents/.skill-lock.json` вычищен от мёртвых записей (остался find-skills).
3. **P3 (три хоста) ✅**: Codex CLI — `codex plugin marketplace add strato-space/plugins` (id `strato-space-plugins`). Claude Code — `claude plugin marketplace add /Users/vp/tools/plugins` — сработал **после фикса** `.claude-plugin/marketplace.json`: Claude Code требует `$schema` + объект `owner` (добавлены). Плагины в Claude пока НЕ установлены (только регистрация маркетплейса).
4. **P4 (процесс обновления) ✅**: задокументирован в README секцией **Updating** (composition → правка манифестов + push + refresh хостов; контент плагинов — тянется из github-источников; channel policy).

## Канальная политика (решение пользователя: «полностью на маркетплейс»)

- Установка — **только через маркетплейс**; `npx skills` как канал больше не использовать.
- Одно и то же обоими каналами = два расходящихся экземпляра — не делать.
- Bare-имена продолжают работать: плагинные скиллы резолвятся и под bare-именами («also loadable as»), `$`-ссылки пользователя не ломаются.
- 6 уникальных bare-скиллов (cua-driver, find-skills, orca-cli, orca-computer-use, orchestration, reverse-engineer-anything) остаются в `~/.agents/skills` как есть; со временем перенести в strato-space/plugins.

## rpa-skills (решено: не подключать)

- `iqdoctor/rpa-skills` — свой маркетплейс (RPA BDD workflow, Logika, token-cost, MikroTik). ВАЖНО: `iqdoctor/*` — собственный профиль пользователя, `strato-space` — его организация (запомнено).
- Локально ничего не установлено (ни клона, ни регистрации, ни скиллов) — удалять было нечего.
- Его Logika дублировала бы плагин `logika`. logika в маркетплейсе указывает на **форк `iqdoctor/logika`** (upstream `EvilFreelancer/logika`) — намеренно, пока PR в апстрим не принят; после принятия PR можно переключить на апстрим.

## Открытое / следующим шагом

- Рестарт ZCode → проверить листинг скиллов/агентов (bare-имена должны резолвиться на плагинные копии).
- Опционально: установить плагины в Claude Code — `claude plugin install <name>@strato-space-plugins`.
- Перенос 6 уникальных bare-скиллов в маркетплейс (когда понадобится).
- Незакоммиченные изменения в ~/tools/plugins: owner-фикс `.claude-plugin/marketplace.json` + README (Updating, Codex-команда, rpa-skills/logika-note) — закоммитить и запушить.
