---
slug: dashboard-redesign
title: Dashboard UI/UX redesign
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-04 17:17
updated: 2026-12-04 17:44
---

# Design — Dashboard UI/UX redesign

## Approach

**Direction.** The approved canvas <https://claude.ai/artifact/3ADs53HXzEikStBvJici3q> is the
visual reference. Blue (`--color-primary` family) carries identity and normal state; orange
(`--color-warn`) appears only for a deviating moment; red/amber/green status colours stay as
today. All colours come from the `@theme` tokens in `frontend/src/styles.css`. This
supersedes the "no mascot imagery" line in `dashboard-foundation/design.md` for the
dashboard: the owl from `LandingPreview.vue` is extracted into a reusable `OwlMark`
component (static pose plus an alert pose), and `public/sentinelai-mark.svg` stays the logo.

**Frontend structure (Phase 0).**

- `vue-router` (history mode). Public routes `/`, `/login`, `/contact` render the existing
  components unchanged. Dashboard routes sit under an authenticated layout with
  `meta.requiresAuth`; the guard restores the session through the existing refresh-cookie
  call before redirecting to `/login?next=<path>`. `next` accepts only same-origin
  dashboard paths.
- Pinia stores: `session` (in-memory access token, environment scope), `overview`,
  `incidents`, `experiments`, `series`. Each store exposes a typed `status`
  (`idle | loading | ready | empty | partial | error`) and never holds telemetry in
  `localStorage`. Only UI preferences (theme, intro dismissed) are persisted.
- `App.vue` becomes a shell with `<RouterView>`. Shared components: `OwlStatus`,
  `RhythmBand`, `ServiceRhythmCard`, `StatusBadge`, `EvidenceTable`, `ConfirmDialog`,
  `MetricChart` (wraps the current `TrendChart` SVG approach; no chart library),
  `ViewState` (skeleton / empty / partial / error).
- View models live in `telemetry/` and `analysis/`; chart components receive plain typed
  series and never call the API.

**Owl status sentence.** `telemetry/owl-status.ts` maps overview data to one Turkish
sentence with a fixed priority: request failed → loading → no services → every service
silent → open incidents → degraded services → some services silent → all healthy. A
partly silent system is reported after incidents and degradation so a real problem is
never hidden behind a stale service. It is rule-based, unit-tested and never an LLM call.

**Rhythm band.** Request count per minute summed across services, drawn as a heartbeat-like
path over the last 60 minutes. A minute is a "deviating beat" when a detection decision with
`is_anomaly=true` exists for that bucket; the beat is orange and is listed under the band as
a link to `/anomaliler?karar=<decision id>`, which opens that decision.
Service cards draw the same for one service; missing buckets render grey and dashed.
`prefers-reduced-motion` disables the sweep animation.

**Incidents.** Two-pane list/detail at `/olaylar/:id` (single pane with back link on
mobile). Detail sections: "Ne oldu?" (template text from root service, start time, member
signals), metric chart with the observed normal band, evidence table (event/decision ID,
detector type/version, configuration version, score/threshold), optional AI suggestion
(existing analyze endpoint, user-triggered, labelled advisory, shows model/version,
confidence, evidence refs), and a status control with `ConfirmDialog` before `resolved`.

**Experiments.** Existing fault-experiment endpoints. The timeline derives its four steps
(started → detected → incident opened → result) from experiment status, the first matching
detection decision and incident membership; detector results come from the evaluation list.

**Backend (Phase 0).**

1. Measure first: record `EXPLAIN ANALYZE` and request timing for the overview in
   `tasks.md`, including time spent in `complete_expired_recoveries`.
2. Replace the correlated `Subquery(latest_window)` with a two-step query: latest
   `window_start` per (service, metric_name) via `values(...).annotate(Max(...))` limited to
   a 24 h lookback window, then one fetch of rows matching those pairs.
3. No new index. Measured 2026-12-04: the two-step query takes 0.10 s on 846,480 local
   aggregate rows with the existing index, so the approved index is not needed and no
   model state changes.
4. Series contract (see API section): fold instances and dimensions server-side.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: no new persisted data. Frontend stores are
  in-memory; `localStorage` holds only `sentinel-dashboard-theme` and
  `sentinel-dashboard-intro-seen`. Existing retention policy for aggregates is unchanged.
- Migration required: no. The overview fix needs no index (see Approach, Backend step 3).

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: every dashboard route requires the existing `IsDashboardUser`
  session; new series endpoint uses `IsDashboardUser` and requires explicit `environment`,
  `start`, `end`, `bucket`, and optional `service`. URLs carry only service name and
  incident UUID; service names are not sensitive (approved 2026-12-04).
- Denial behaviour: 401 → router redirects to `/login?next=…`; 403 → in-page "erişim yok"
  state; unknown service/incident → not-found state.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: none new. Existing incident status change, incident analyze
  request and fault-experiment create/stop/repeat are reused; the UI adds a confirmation
  step before `resolved` and before starting an experiment.
- Audit and safe logging decision: existing actor recording in `transition_incident` stays;
  no tokens, telemetry payloads or AI output in browser console or analytics.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: new `telemetry-series.v1` response; buckets of
  1, 5 or 15 minutes; max range 24 h; max 500 points per service; instances and dimension
  fingerprints are folded and never returned. Overview keeps its `telemetry.v1` shape.
- Redaction and external-egress decision: no new external egress. AI suggestion uses the
  existing redacted, bounded incident context.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: read endpoints are idempotent;
  store refreshes cancel stale requests (`AbortController`) so out-of-order responses are
  dropped. Fault-injection controls stay server-side and limited to local/demo. Rollback is
  reverting the branch; there is no schema change.

## Probe findings

- `backend/demo/views.py:386` — `SystemOverviewView` filters `window_start=Subquery(...)`
  with a correlated subquery per (service, metric_name); superuser reads also call
  `complete_expired_recoveries` synchronously.
- `backend/demo/models.py:88` — only index is `(window_start, environment, service, metric_name)`.
- Overview baseline (2026-12-04, local, 846,480 aggregate rows, 78 service/metric pairs):
  the correlated subplan ran 846,480 times, `Execution Time: 20376.966 ms`.
  `complete_expired_recoveries` took 0.002 s and is not a cause.
- Dimension cardinality: about 20,895 distinct `dimensions_fingerprint` values per
  service/metric pair (92,014 overall). This inflates row counts and is a telemetry
  contract issue outside this spec; recorded for a follow-up spec.
- `backend/demo/views.py:516` — aggregates endpoint returns one point per instance/metric
  row, and superuser reads call `aggregate_minute` synchronously.
- `frontend/src/components/SystemOverview.vue` — renders `overview?.services.length ?? 0`
  and `?? 0` counters, which show fabricated zeros while loading.
- `frontend/src/App.vue` — 658 lines; views `home | overview | service | anomalies |
  incidents | faults` are switched through `activeView`; public pages are chosen from
  `window.location.pathname`; login markup lives inline.
- `backend/demo/incidents.py:125` — status transitions are already validated server-side.
- `frontend/package.json` — no router or store library yet.

## Rejected alternatives

| Option | Why not |
|---|---|
| Chart library (ECharts, Chart.js) | The rhythm look is custom SVG; a library adds weight and theming work for two chart types. |
| LLM-written owl sentence | Status must be deterministic, instant and traceable; LLM output is advisory only. |
| Caching overview in Redis first | Hides a slow query instead of fixing it; reconsider only if the rewritten query still misses the target. |
| Keeping view switching in `App.vue` | No deep links or reload; the file keeps growing. |

## API and data contract

- `GET /api/telemetry/v1/overview/` — unchanged response; faster query.
- `GET /api/telemetry/v1/series/?environment=&start=&end=&bucket=1m|5m|15m&metric=&service=`
  (endpoint approved 2026-12-04) →
  `{ "schema_version": "telemetry-series.v1", "environment", "start", "end", "bucket",
  "metric", "series": [{ "service", "unit", "points": [{ "timestamp", "count", "average",
  "p95", "maximum" }], "missing_buckets": [timestamp] }], "deviations": [{ "timestamp",
  "service", "decision_ids": [uuid] }] }`.
  Errors: 400 for malformed or over-bound range, 401/403 as today, 404 for unknown service.
- Incident chart "normal band": computed client-side from the series of the preceding 60
  minutes (p10–p90), labelled "gözlenen aralık" (approved 2026-12-04).
