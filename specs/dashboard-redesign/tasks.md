---
slug: dashboard-redesign
title: Dashboard UI/UX redesign
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-04 17:17
updated: 2026-12-04 17:31
---

# Tasks — Dashboard UI/UX redesign

## Phase 0 — Probe and gates

- [x] Read applicable rules (`CLAUDE.md`, `specs/README.md`, `frontend/.ai/`, `backend/.ai/`).
- [x] Probe overview view, aggregate model/index, aggregates endpoint, `App.vue` structure.
- [x] Resolve open questions in `requirements.md` and confirm all five gates in `design.md` (2026-12-04).
- [x] Record baselines (2026-12-04): frontend build OK and 11/11 tests; backend `demo.tests` 150 OK
      (47.7 s); overview query 20.38 s (`EXPLAIN ANALYZE`, see design probe findings).

## Phase 1 — Implement

### Phase 0 — Foundation

- [x] Add `vue-router` 4.6.5 and `pinia` 3.0.4 with exact versions.
- [x] Router with public and authenticated routes, session-restoring guard, safe `next` redirect, `/app` legacy redirect and not-found page.
- [x] Pinia stores `session`, `scope`, `overview`, `series`, `incidents`, `experiments` with typed status and a latest-request gate that drops stale responses.
- [x] Split `App.vue` into a `<RouterView>` shell, `DashboardLayout` and route views; landing and contact render unchanged.
- [x] Move the login markup verbatim into `LoginView` (DOM hash and card geometry identical to the previous build, 2026-12-04).
- [x] Remove fabricated zeros from the overview counters while loading.
- [x] Backend: rewrite overview latest-window query (20.38 s → 0.10 s on local data); existing overview tests pass.
- [x] Backend: no index or model change needed (decision recorded in design).
- [x] Backend: `telemetry-series.v1` endpoint, serializer and tests (scope, bounds, malformed input, empty, folding, deviations, access).
- [x] Frontend: typed series service and `rhythmBeats` view model with tests.

### Phase 1 — Overview and incidents

- [ ] Shared visual components: `OwlMark` (from `LandingPreview.vue`), `OwlStatus`, `RhythmBand`, `ServiceRhythmCard`, `StatusBadge`, `EvidenceTable`, `ConfirmDialog`, `MetricChart`, `ViewState`.
- [ ] Overview: owl sentence rules + tests, rhythm band, service rhythm cards, stale-data rendering.
- [ ] Incidents: list/detail layout, "Ne oldu?", normal-band chart, evidence table, advisory AI panel, resolve confirmation.

### Phase 2 — Service detail and experiments

- [ ] Service detail with time-range control and grouped series; fold today's anomalies view into it and retire `/anomaliler`.
- [ ] Experiments form, live timeline and detector results table.

### Phase 3 — Polish

- [ ] Dashboard dark theme from tokens; contrast check in both themes.
- [ ] Mobile layouts at 375 px.
- [ ] Accessibility pass (keyboard, focus, chart text alternatives, reduced motion; navigation as links).
- [ ] Dismissible first-visit introduction replacing the `/rehber` guide.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Frontend build | `auto:build` | `npm run build` OK, 2026-12-04 17:30 |
| Frontend tests | `auto:test` | `npm test` 9 files, 24 tests passed, 2026-12-04 17:30 |
| Backend tests | `auto:test` | `manage.py test demo.tests` 158 OK (150 baseline + 8 series), 2026-12-04 17:33 |
| Login redirect and return | `auto:test` | `router/access.test.ts` passed; browser check `/olaylar/abc?x=1` → `/login?next=…`, 2026-12-04 |
| No zeros while loading | `auto:test` | `stores/overview.test.ts`, `components/system-overview.test.ts` passed |
| Overview < 1 s | `manual:api` | 20.38 s → 0.10 s (view call on local data), 2026-12-04 17:25 |
| Login unchanged | `manual:ui` | DOM hash 371068027 and card rect identical before/after, 2026-12-04 |
| Deep links reload (signed in) | `manual:ui` | pending: needs a signed-in session |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: dashboard-redesign`.
