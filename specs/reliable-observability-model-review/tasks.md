---
slug: reliable-observability-model-review
title: Reliable observability and model review
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-11-28 09:47
updated: 2026-11-28 09:47
---

# Tasks — Reliable observability and model review

## Phase 0 — Contract and safety

- [x] Inspect current repair, model split/comparison, incident evidence and frontend views.
- [x] Record local-only scopes, retention, no-migration and no-auto-activation gates.

## Phase 1 — Implementation

- [x] Add bounded missed-window recovery and focused idempotency tests.
- [x] Add quality.v1 API and data-health UI with loading/empty/stale states.
- [x] Add one same-window comparison/promotion review with explicit support and frozen holdouts.
- [x] Improve incident evidence linkage and inspectable LLM references.
- [x] Expose evaluation denominators, active version, delay and data age in UI.
- [x] Train the frozen feature variant as inactive candidates for eligible local services and record validation support without promotion.

## Phase 2 — Verification

| Criterion | Tag | Evidence |
|---|---|---|
| Backend regression | `auto:backend-tests` | 122 tests passed with local SQLite settings, excluding the unrelated auth module which requires the unavailable local `bcrypt` package. |
| Frontend typecheck/build | `auto:frontend-build` | 10 Vitest tests passed; `vue-tsc --noEmit` and Vite build passed. |
| Live collection continuity and freshness | `manual:live-collection` | Last local watch entry at 06:55 UTC was healthy; deployment/restart waits until the active collection run completes. |
| Inactive candidate training | `auto:backend-tests` | 2026-11-29: chronological gate opened for all five services. The fixed absolute/relative/dependency variant was fitted as five `trained` artifacts; 130 complete later-day normal windows per service were evaluated. Candidate versus active alert counts: orders 7/1, payments 4/8, inventory 7/12, notifications 11/5, reporting 10/3. Promotion review remained ineligible for all five due to absent fresh fault experiments and common clean comparison support. 142 backend tests passed. |

- [x] Record limitations from the current 28 November data gate; do not claim model improvement before the independent checks.

The data gate has not yet supplied enough independent complete normal windows and fresh fault experiments. The promotion review therefore blocks a new candidate. The controlled comparison command and UI report support counts without claiming better generalization. Automatic replay updates missing aggregates and feature rows only; it does not retroactively rewrite persisted detector decisions. The new periodic task and API/UI remain staged in the development checkout until the collection run can be safely restarted.
