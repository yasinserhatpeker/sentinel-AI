---
slug: dashboard-home-and-tour
title: Dashboard home page and first-visit tour
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-04 21:50
updated: 2026-12-04 22:03
---

# Tasks — Dashboard home page and first-visit tour

## Phase 0 — Probe and gates

- [x] Read applicable rules, the old guide and the approved `localStorage` key.
- [x] Resolve open questions (2026-12-04).
- [x] Record baselines (2026-12-04): frontend build OK and 69/69 tests on the `dashboard-sentinel-design` working tree.

## Phase 1 — Implement

- [x] `analysis/tour.ts` and `analysis/home-copy.ts` with tests (steps, navigation, seen flag, copy rules).
- [x] `SentinelTour.vue`: overlay, cut-out, speech card, focus handling, resize tracking, reduced motion.
- [x] `HomeView.vue` per this design.
- [x] Router: `/ana-sayfa`, `/rehber` redirect, `home` nav meta; layout nav item, `data-tour` marks, auto-start and first-visit landing.
- [x] Remove `GuideView.vue`, `HomeDashboard.vue` and unused `home-*` CSS.
- [x] Mark `dashboard-redesign` Phase 3 intro task as moved here.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Type-check, build, unit tests | `auto:build` | `npx vitest run` 75/75 and `npm run build` OK, 2026-12-04 21:55 |
| Tour logic, seen flag, copy rules | `auto:test` | `analysis/tour.test.ts` in the same run |
| First visit lands on Ana sayfa and starts the tour; after Escape the flag is set and `/genel-durum` opens without the tour | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03 |
| Six steps highlight Ana sayfa → Deneyler → Ana sayfa in order; last button "Bitir"; centred card below 820 px | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03; 1440 px and 572 px |
| Focus starts inside the dialog | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03 |
| Reduced motion: "Hareketi azalt" sets `dash-still`; `.dash-rise` animation is `none` | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03 |
| 375 px: no horizontal overflow | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: dashboard-home-and-tour`.
