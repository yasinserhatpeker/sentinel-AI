---
slug: presentation-ux-improvements
title: Plain incident suggestions, a calmer incident list, live detection notice, spread diagram, accessibility and yesterday comparison
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-05 14:35
updated: 2026-12-09 17:30
---

# Tasks — Plain incident suggestions, a calmer incident list, live detection notice, spread diagram, accessibility and yesterday comparison

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines: backend 194 OK, frontend 94 passed (5 December 2026, before this spec).

## Phase 1 — Implement

1. **Analysis text**
   - [x] Case-insensitive service and deployment alias restore, with tests.
   - [x] Read-time alias restore in the incident detail view, with tests. The stored row is never rewritten.
   - [x] Prompt tone rules and `prompt_version`, with tests.
     - The first live run gave direct prose but informal imperatives ("incele").
     - A rule asking for polite 'siz' imperatives was added.
2. **Incident list**
   - [x] Default "Açık" tab, recent/older grouping, auto-open for a selected old incident, with tests (`splitByAge`).
   - [x] Rows moved to `IncidentRow.vue`.
3. **Live detection notice**
   - [x] Bounded polling in the layout and a `DetectionNotice` component, with tests (`detection-notice.test.ts`).
4. **Spread diagram**
   - [x] `spreadLayout` function and `SpreadDiagram` component, with tests (`spread-layout.test.ts`).
5. **Yesterday comparison**
   - [x] Toggle, shifted query and dashed reference line, with tests (`shiftPoints`, `seriesPath`).
   - [x] Added a note when yesterday has no data for the window.
6. **Accessibility**
   - [x] Contrast and focus audit in both themes, then fixes. Findings:
     - **Fixed:** In the light theme, the incident finding values ("Tespit", "Sapma düzeyi") were dark text on the dark scene card, with a contrast ratio of 1.0. They now use `--color-band-ink`.
     - **False positives (no change):**
       - Selected segmented tabs. Their text sits on a sliding indicator the script cannot see. The pair is `--color-on-heading` on `--color-heading`: `#0b1422` on `#f3f7fd` (dark theme) and `#ffffff` on `#17324d` (light theme), both above 12:1.
       - The trace button and the evidence table inside the closed "Karar kaydı" details. They are not focusable while closed. When opened, they show the 3 px focus outline.
     - **Clean:** All focusable elements on ana-sayfa, genel-durum, servisler, olaylar and deneyler show the global 3 px `--color-focus` outline. No shared colour tokens needed changing.
     - **Fixed after a user report:** In the dark theme, the evidence table cells were invisible. `:root` had a fixed `color: #1c2632`, so any text without its own colour inherited light-theme ink on dark cards.
       - `:root` now uses `var(--color-ink)`, and every `.dark` scope sets `color: var(--color-ink)`.
       - The scripted audit had missed it because the table rows load after the audit ran.
7. **Dropdowns (added 2026-12-05 at the user's request, frontend only)**
   - [x] Shared `SelectMenu.vue` (select-only combobox).
     - Its open list matches the top bar menus in both themes.
     - Keyboard: arrows, Home/End, type-ahead, Enter/Space, Escape/Tab. Clicking outside closes it.
     - A hidden input keeps native `required` validation.
   - [x] Replaced the three native selects: Deneyler service, contact team size and contact interest.
   - [x] Guard test `select-menu.test.ts` keeps native `<select>` out of `.vue` files.
8. **Experiment-to-incident match (added 2026-12-05 at the user's request, frontend only)**
   - [x] Deneyler step 4 had linked any later incident to a run. A 09:55 run showed "Olay 13:45'te açıldı".
   - [x] `experimentWindow` now bounds the match: from 1 minute before the start to 5 minutes after the latest of expiry, stop or recovery.
   - [x] When no incident opened in the run, the step links the open incident that the run's deviation joined, as "Sapma 09:30'da açılan olaya eklendi". Correlation joins a deviation to an incident seen within 15 minutes.
   - [x] `detectionNotice` uses the same rule.
9. **Plain end-user text (added 2026-12-09 at the user's request, frontend only)**
   - [x] Incident record: "Yakalayan: Sentinel" with a plain method hint; no detector type, model version or evidence ID column.
   - [x] Related records: trace IDs hidden behind "Bu isteği tüm servislerde izle"; `http.server` shown as "Gelen istek"; unknown codes hidden.
   - [x] Labels for `first_anomaly` and `queue_oldest_age_max_seconds`; unknown keys render as nothing.
   - [x] Record note speaks of Sentinel, not "model sürümü ve ayarlar".
   - [x] Removed the unused `detectorLabel` ("Isolation Forest") and its test line.
   - [x] Guard test `plain-ui.test.ts`.
   - [x] Wider pass over the dashboard and landing page, same day:
     - "Yerel ortam / local environment" → "demo ortamı" in the tour, home page, glossary and Deneyler.
     - Incident chart legend "Gözlenen aralık (… p10–p90)" → "Olağan aralık (olaydan önceki 60 dakika)".
     - Incident record metrics use the evidence-row labels and units (%, ms, MB); error rate no longer shows as a raw fraction. "İki pencerede doğrulandı" → "Art arda iki ölçümde doğrulandı".
     - Landing animation: the mascot "Sentinel" acts (not "SentinelAI"), `5xx` → "HATA"/"ERROR", Turkish `JOB`/`RUN` → "İŞ"/"YÜK". Preview caption drops "yerel".
     - Left as they are: Kurulum environment variables and the release `curl` example (the engineer connecting a service needs them), and "p95" in metric names (explained in the home-page glossary).
     - Guard test extended to copy: developer words fail `plain-ui.test.ts`.
   - [x] Calmer dashboard cards, 2026-12-09 at the user's request (the selected-card stripe and similar decoration read as generated):
     - Removed: the 3px left stripe on the selected incident, hover slides and lifts on rows, cards, buttons, menu links and top-bar icons, the drifting blurred shapes behind seven panels (`DriftShapes.vue` deleted), the moving glow on the rhythm band, and the two-colour gradient on the home flow line.
     - Card styles by role: the incident list is one panel with hairline dividers and a status dot per row; overview service cards carry their state (orange tint and border when deviating, dashed and muted when silent); the home "Ekranlar" links are filled tiles without a border.
     - Kept: landing-page visuals and the live pulse dot.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Alias restore (write and read) | `auto:test` | `test_aliases_are_restored_in_any_case_and_unknown_indexes_stay` and `test_stored_result_is_served_with_aliases_restored_without_rewriting_it` pass, 2026-12-05 |
| Prompt tone and version | `auto:test` | Assertions in `test_openai_receives_redacted_linked_evidence_and_restores_citations` pass, 2026-12-05 |
| Backend suite | `auto:test` | `python manage.py test demo --settings=config.test_settings`: Ran 196 tests, OK, 2026-12-05 14:45 |
| Incident list grouping | `auto:test`, `manual:ui` | `splitByAge` test passes. Browser: opens on "Açık 84", 11 recent rows, "Daha eski olaylar (73)" closed, 2026-12-05 |
| Detection notice | `auto:test`, `manual:ui` | 3 unit tests pass. Manual check with a live experiment is pending (planned for the 8 December rehearsal). 2026-12-09 run not shown: the tab was in the background during the only usable 89 s (first payments-api decision 10:45:52, polling stopped with recovery at 10:47:21). Still pending |
| Spread diagram | `auto:test`, `manual:ui` | 2 unit tests pass. Browser: inventory-api incident shows 5 nodes, root orange, 3 dependency arrows and caption, 2026-12-05 |
| Accessibility audit | `manual:ui` | Scripted contrast and focus audit, both themes, 5 pages. One real failure, fixed. Details in Phase 1, item 6, 2026-12-05 |
| Yesterday comparison | `auto:test`, `manual:ui` | Path and shift test passes. Browser: shifted request sent and empty-data note shown. Stored data starts 2026-12-04 19:00 UTC, so a drawn line can be checked only after 2026-12-05 19:00 UTC. 2026-12-09: on orders-api with the 24-hour range the shifted series draws as a dashed `hc-reference` line (dash 5px 4px) on all three charts, split into three segments where yesterday had no data. |
| Frontend tests and build | `auto:test`, `auto:check` | `npx vitest run`: 105 passed. `npm run build`: passed, 2026-12-05 14:55 |
| Experiment-to-incident match | `auto:test`, `manual:ui` | Window and joined-incident tests pass. Browser: the 09:55 inventory-api run now shows "Sapma 09:30'da açılan olaya eklendi" and links that incident, 2026-12-05 |
| Plain end-user text | `auto:test`, `manual:ui` | `plain-ui.test.ts` 3 tests fail on the previous code and pass now. `npx vitest run`: 151 passed; `npm run build`: passed. Browser: incident cbb1a255 record, related records and chart legend show no UUID, hex ID, model version, detector name, raw key or developer word; signed-out landing page at 127.0.0.1:5174 shows no `5xx`, "yerel" or "SentinelAI" as the actor, 2026-12-09 |
| Calmer dashboard cards | `auto:test`, `manual:ui` | `npx vitest run`: 151 passed; `vue-tsc` and `vite build` passed. Browser, light and dark: incident list as one panel with selected row tint, orders-api card tinted while deviating, home tiles filled, 2026-12-09 |
| Dropdowns | `auto:test`, `manual:ui` | Guard test passes. Browser: Deneyler and contact menus open, keyboard and outside click work, required inputs report `valueMissing`, 2026-12-05 |

- [x] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: presentation-ux-improvements`.
