---
slug: dashboard-dark-theme
title: Dark theme toggle for the dashboard
author: Yasin Serhat Peker
area: frontend
status: done
created: 2026-12-04 23:12
updated: 2026-12-05 10:09
---

# Tasks — Dashboard dark theme

## Phase 0 — Probe and gates

- [x] Read the theme tokens, the landing toggle and dashboard colour use.
- [x] Resolve open questions (2026-12-04).

## Phase 1 — Implement

- [x] Shared theme state with tests; html class while the dashboard is mounted.
- [x] Top-bar theme button.
- [x] Replace hard-coded dashboard colours with tokens; dark values; contrast check.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Type-check, build, unit tests | `auto:build` | `npx vitest run` 90/90 and `npm run build` (vue-tsc + vite) OK, 2026-12-04 23:13 |
| Theme read, toggle, html class only while mounted | `auto:test` | `composables/public-preferences.test.ts` in the same run |
| Contrast in the dark theme | `manual:ui` | WCAG ratios computed for 21 text, link, button, warning, status and chart pairs; all at or above AA (text 4.5, non-text 3), lowest 3.39 (switch on its track), 2026-12-04 23:13 |
| Pages in both themes | `manual:ui` | partly verified on localhost:5174 (worktree build), signed in, 2026-12-04 23:14–23:17: Ana sayfa, Genel durum, Servisler, Olaylar with Sentinel's finding, Deneyler at 1440 px dark; Deneyler light (matches the previous look); Genel durum at 375 px dark. Pending: tour, confirm dialog, undo toast and skeletons in dark. |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: dashboard-dark-theme`.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- Every dashboard page, the tour, dialogs, toast and skeletons checked in dark and
- Record every automatic command result.
- Confirm the commit trailer uses `Spec: dashboard-dark-theme`.
