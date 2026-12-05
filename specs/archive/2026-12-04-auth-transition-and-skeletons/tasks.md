---
slug: auth-transition-and-skeletons
title: Sign-in and sign-out loading screen, and skeletons for slow views
author: Yasin Serhat Peker
area: frontend
status: done
created: 2026-12-04 22:58
updated: 2026-12-05 10:09
---

# Tasks — Auth transition and skeletons

## Phase 0 — Probe and gates

- [x] Read the session store, router guard, login and sign-out paths and loading states.
- [x] Resolve open questions (2026-12-04).

## Phase 1 — Implement

- [x] Session transition state with tests.
- [x] `AuthTransition.vue`, mounted in `App.vue`; router `afterEach`.
- [x] A sign-in without a deep link lands on Ana sayfa.
- [x] Skeleton variants and the listed views.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Type-check, build, unit tests | `auto:build` | `npx vitest run` 87/87 and `npm run build` (vue-tsc + vite) OK, 2026-12-04 23:03 |
| Transition start/end points, show delay, 2 s / 600 ms minimum | `auto:test` | `stores/session.test.ts` in the same run |
| Failed sign-in leaves no screen; form error shows | `auto:test` | same run; also in the browser with a non-existent test user, 2026-12-04 22:58 |
| Sign-in and sign-out transition | `manual:ui` | partly verified on localhost:5174 (worktree build), 2026-12-04 22:57–23:03: the sign-in screen (light, forced state, about 800 px); the real sign-out landing on the dark public page at 1440 px (leaves after 2 s); a sign-in landing on Ana sayfa; a reload restoring the session. Pending: 375 px and the author's own look at the 2 s timing. |
| Skeletons on first load | `manual:ui` | API calls delayed by 5 s in the page, 2026-12-04 23:00–23:02: Servisler chart panels and header, Deneyler flow (dark) and history, Olaylar detail at 1440 px. The rhythm band, metric panel, trace search and suggestion skeletons use the same variants and were checked by build only. |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: auth-transition-and-skeletons`.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- Sign-in, sign-out and reload transitions checked in the browser, light and dark,
- Record every automatic command result.
- Confirm the commit trailer uses `Spec: auth-transition-and-skeletons`.
