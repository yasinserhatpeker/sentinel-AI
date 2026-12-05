---
slug: dashboard-redesign
title: Dashboard UI/UX redesign
author: Yasin Serhat Peker
area: platform
status: done
created: 2026-12-04 17:17
updated: 2026-12-05 10:09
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

- [x] Shared visual components in `components/dashboard/`: `OwlMark` (from `LandingPreview.vue`), `OwlStatus`, `RhythmBand`, `ServiceRhythmCard`, `StatusBadge`, `EvidenceTable`, `ConfirmDialog`, `MetricChart`, `IncidentMetricPanel`. A separate `ViewState` was not needed: views use the store status directly.
- [x] Overview: owl sentence rules + tests, rhythm band (ECG path + tests), service rhythm cards, grey dashed line for silent services, 30 s refresh while visible. `SystemOverview.vue` retired.
- [x] Incidents: "Ne oldu?" story + tests, observed-range chart (p10–p90 of the 60 min before start) + tests, evidence table, advisory AI panel with model/confidence/evidence count, native-dialog confirmation before `resolved`.
- [ ] Signed-in visual check of overview and incident detail (needs the author's session).

### Phase 2 — Service detail and experiments

- [x] Service detail with time-range control and grouped series; fold today's anomalies view into it and retire `/anomaliler`. Moved to `dashboard-sentinel-design` (2026-12-04).
- [x] Experiments form, live timeline and detector results table. Moved to `dashboard-sentinel-design` (2026-12-04).

### Phase 3 — Polish

- [ ] Dashboard dark theme from tokens; contrast check in both themes.
- [ ] Mobile layouts at 375 px.
- [ ] Accessibility pass (keyboard, focus, chart text alternatives, reduced motion; navigation as links).
- [x] Dismissible first-visit introduction replacing the `/rehber` guide. Moved to `dashboard-home-and-tour`.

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
| Owl sentence is rule-based | `auto:test` | `telemetry/owl-status.test.ts` passed, 2026-12-04 |
| Silent service is grey/dashed, never zero | `auto:test` | `telemetry/series.test.ts`, `telemetry/rhythm-path.test.ts` passed, 2026-12-04 |
| Phase 1 frontend build and tests | `auto:build` / `auto:test` | `npm run build` OK; `npm test` 36 passed, 2026-12-04 17:44 |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: dashboard-redesign`.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- Frontend type-check and production build pass. → `auto:build`
- Frontend unit tests pass, including new router-guard and store lifecycle tests. → `auto:test`
- Backend tests pass, including overview-query and series-endpoint tests for scope
- Unauthenticated access to any dashboard route redirects to `/login` and returns to
- `/servisler/:name` and `/olaylar/:id` load directly from a fresh tab and on reload;
- Overview endpoint responds in under 1 s on the local demo data set; before/after
- While overview data is loading, no counter or service count shows `0`. → `auto:test`
- Series endpoint returns at most one point per bucket per service, rejects ranges above
- Login screen renders identically before and after (screenshot comparison). → `manual:ui`
- Overview shows the owl status sentence, the rhythm band and one rhythm card per
- A service without recent data shows a grey dashed line and a "veri gelmiyor" label,
- The owl sentence is produced by deterministic rules from overview data, not by an LLM. → `auto:test`
- Incidents list/detail shows "Ne oldu?", a chart with the observed normal range,
- AI suggestion is requested only on user action, is labelled advisory, and shows
- Marking an incident resolved requires a confirmation dialog; cancel sends no request. → `auto:test`
- Service detail shows grouped series for the selected time range with explicit
- Experiments shows the form and a live timeline (started → detected → incident opened →
- Experiment creation remains limited to local/demo environments. → `auto:test`
- Dashboard dark theme uses only `@theme` tokens; text meets WCAG AA contrast in both
- All screens are usable at 375 px width with no horizontal page scroll. → `manual:ui`
- All interactive elements are keyboard reachable with visible focus; charts have text
- First-visit introduction can be skipped and is not shown again on that browser. → `auto:test`
- Signed-in visual check of overview and incident detail (needs the author's session).
- Dashboard dark theme from tokens; contrast check in both themes.
- Mobile layouts at 375 px.
- Accessibility pass (keyboard, focus, chart text alternatives, reduced motion; navigation as links).
- Record every automatic command result.
- Confirm the commit trailer uses `Spec: dashboard-redesign`.
