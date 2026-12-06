---
slug: ui-ux-audit
title: Fix the navigation, interaction and consistency issues found in the dashboard audit
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-06 19:46
updated: 2026-12-06 20:02
---

# Tasks — Fix the navigation, interaction and consistency issues found in the dashboard audit

## Phase 0 — Probe and gates

- [x] Read applicable rules, the router, the incident and service views and the top bar.
- [x] Audit every dashboard page in the browser: dark and light, Turkish and English, desktop and 375 px.
- [x] Record blocking decisions in `design.md`.
- [x] Resolve open questions 1–4 with the user (approved as recommended, 19:55).
- [x] Record the baseline: 2026-12-06 19:55 `npx vitest run` 141 passed.

## Phase 1 — Implement

- [x] Routing: R1, R2, R3, R4, R5 with tests.
- [x] Interaction: I1 (`composables/exclusive-menu.ts`), I2, I3 (36 hover rules behind `(hover: hover)`. `SelectMenu.vue` left as it is, because the contact form uses it).
- [x] Layout: V1, V2, V3, V4.
- [x] Copy: C1, C2, C3, C4, C5, C6 with tests.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| R1 next path | `auto:test` | 2026-12-06 20:02 `access.test.ts` keeps `/kurulum`, unsafe cases still dropped. Browser: `/login?next=/kurulum` → `/kurulum` |
| R2 logo | `manual:ui` | 2026-12-06 20:02 logo `href=/ana-sayfa`, label "SentinelAI, ana sayfaya git" |
| R3 unknown service | `manual:ui` | 2026-12-06 20:02 `/servisler/does-not-exist` shows the service links and one note, no charts and no Sentinel line |
| R4 unknown incident | `auto:test` + `manual:ui` | 2026-12-06 20:02 `/olaylar/0000…` shows "Bu olay bulunamadı" once, without the empty-tab and pick lines. Olaylar in the menu then opens the newest incident with no error |
| R5 starting tab | `auto:test` | 2026-12-06 20:02 `startingTab` tests (Açık with items, Tümü when Açık is empty or the selection is elsewhere). Browser: 0 open, 11 resolved → Tümü, selected incident visible |
| I1 menus | `manual:ui` | 2026-12-06 20:02 account then language: only the language menu open. Project then settings, settings then project: one open each time. `exclusive-menu.test.ts` |
| I2, I3 hover | `manual:ui` | 2026-12-06 20:02 pointer over "Hafif": text rgb(168,179,193) → rgb(230,236,243) with a background. All dashboard `:hover` rules sit inside `@media (hover: hover)` |
| V1 snippet | `manual:ui` | 2026-12-06 20:02 `white-space: pre`, the block scrolls sideways, the page does not |
| V2 figures | `manual:ui` | 2026-12-06 20:02 desktop pane: 4 figures on one row. 375 px: two rows of two |
| V3, V4 phone top bar and project list | `manual:ui` | 2026-12-06 20:02 375 px: button shows "Demo ortamı", actions spread on one row, no overflow. Project list fades while more is below, fade goes at the bottom |
| C1 service status | `auto:test` + `manual:ui` | 2026-12-06 20:02 `serviceSentence` tests. Browser: orders-api with latency above range reads "Yanıt süresi şu an olağan aralığın üstünde, ama sapma sayacak kadar değil." |
| C2 numbers | `auto:test` | 2026-12-06 20:02 `formatPercent` test (`%5,5` / `5.5%`), evidence row `%0,4` |
| C3 ratio | `auto:test` | 2026-12-06 20:02 CPU 1.4 against 0.9 shows `%1`, `%1`, "aynı" |
| C4, C5, C6 names | `manual:ui` | 2026-12-06 20:02 Deneyler lists the eight Turkish names, English mode keeps the English ones. Language button reads "TR" with label "Dil: Türkçe". Both menus say "Kurulum ve anahtarlar" |
| Tests, typecheck, build | `auto:check` | 2026-12-06 20:02 `npx vitest run` 147 passed (35 files), `npx vue-tsc --noEmit` clean, `npx vite build` passed, `git diff --check` clean. No console errors or horizontal overflow on any dashboard page |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: ui-ux-audit` (014049e, 481840d).
