---
slug: dashboard-top-bar
title: Dashboard top bar with greeting, account and settings
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-04 21:56
updated: 2026-12-04 22:03
---

# Tasks — Dashboard top bar

## Phase 0 — Probe and gates

- [x] Read the layout, session store and existing account menu.
- [x] Resolve open questions (2026-12-04).

## Phase 1 — Implement

- [x] `analysis/greeting.ts` with boundary tests.
- [x] `TopBar.vue` with greeting, settings menu and user menu.
- [x] Layout: mount the top bar; move the account menu out of the sidebar; prune CSS.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Type-check, build, unit tests | `auto:build` | `npx vitest run` 78/78 and `npm run build` OK, 2026-12-04 22:00 (after review fixes) |
| Greeting boundaries, motion flag | `auto:test` | `analysis/greeting.test.ts` in the same run |
| Top bar and brand share one centre line (48 px) | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03; 1440 px |
| Settings menu: Öğreticiyi başlat, Hareketi azalt switch (`aria-checked`, stored, toggles `dash-still`); Escape closes and returns focus | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03 |
| Account menu: username, role, Nasıl kullanılır?; closes on outside click | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03 |
| 375 px: icons and icon-only sign-out in one row, no overflow | `manual:ui` | signed-in session on the Docker frontend (localhost:5174), 2026-12-04 22:03 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: dashboard-top-bar`.
