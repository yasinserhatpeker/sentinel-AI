---
slug: incident-page-evidence
title: Incident page evidence - what changed before, what is different, what happened
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-12 16:28
updated: 2026-12-12 16:45
---

# Design - Incident page evidence - what changed before, what is different, what happened

## Approach

**Releases (frontend only).** `context.deployments` already carries service, relation
(`member` or `dependency`), `deployment_id`, `deployed_at` and `minutes_before_start`.
The "Deviation" section renders one sentence per row with the same wording rules as the
timeline release entry in `incident-timeline.ts`. `MetricChart.vue` gets an optional
`markers` prop (time and label). `IncidentMetricPanel.vue` passes the release times that
fall inside its range. The line uses the muted ink with a dashed stroke, so it does not
compete with the orange "outside normal" rule. The existing incident start marker stays.

**What is different (new read endpoint).** `GET /api/incidents/v1/<id>/difference/`.
The helper lives next to `build_incident_context` in `incidents/analysis.py` and reuses its
service set and window. The incident window is `started_at - 5 min` to
`last_seen_at + 10 min`, as the context uses. The normal window is the 60 minutes before
the incident start, minus any five-minute window flagged by a detection decision.

A record is "bad" when it is a log with severity `error` or a span whose `duration_ms` is
above the service's p95 in the normal window. For each
dimension (`deployment_id`, `event_code`, `service`) and value, the helper computes the
value's share among the incident's bad records and its share among all records of the
normal window, and the lift (incident share minus normal share). Comparing against all
normal records, not only bad ones, keeps a value present everywhere at zero lift even
when the normal window has no bad records. It keeps values with lift of at least 20
points and at least 5 bad incident records, and returns the top five. The service
dimension is skipped for a single-service incident. Counting
is done in the database with `values(...).annotate(Count(...))`, bounded by the indexed
`(environment, service, observed_at)` filter. No row-by-row loop over all evidence.

Each window must have at least 20 records. Otherwise the response has empty `rows` and
`short_window: "incident" | "normal"`, and the page says so in one sentence.

**Similar past incidents (new read endpoint).** `GET /api/incidents/v1/<id>/similar/`.
It filters `Incident` by workspace, environment and `root_service`, keeps incidents that
started before this one, and matches the lead metric of the finding (`finding.lead_metric`,
the field incident-signal-consistency introduced). It reads only the 10 newest such
candidates, so the request stays bounded, orders newest first and returns up to three.
The lead metric is computed from decisions and feature windows only (`decision_context`),
which outlive raw telemetry. When the incident has no lead metric, the root service
alone matches. "How it ended" comes from the `resolved` timeline event's actor: `system` means
it settled by itself, a user means someone resolved it. An open incident is "still open".

**What happened (frontend only).** `timelineEntries()` already merges timeline events and
releases in time order. Its copy is rewritten as plain sentences (for example "14:05
checkout-api went outside its normal", "14:12 incident opened", "14:40 back to normal").
The list moves above the decision record as a visible sub-block of the "Incident" section.
The decision record keeps the measurements, the note and related records.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: read-only over `Incident`,
  `IncidentTimelineEvent`, `DetectionDecision`, `TechnicalEvidence` and `DeploymentEvent`,
  which are already kept. Nothing new is stored. Raw evidence and releases follow
  `RAW_TELEMETRY_RETENTION_DAYS`. When they are gone, the difference endpoint returns
  `retained: false` and the page says the records are no longer kept.
- Migration required: no

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: both views extend `IncidentScopedView` and load
  the incident through `scoped_incident()`, like `IncidentDetailView`. They take the same
  required `environment`, `service` and `language` query parameters. Every query then
  filters by the incident's workspace and environment. The difference query is limited to
  the incident's member services and its two time windows, and the similar query to
  incidents that started before this one.
- Denial behaviour: the same as incident detail. Unauthenticated returns 401.
  An incident in another workspace, another environment or not containing the requested
  service returns 404 `incident_not_found`, without revealing that it exists.

### Mutation, audit and logging

- Status: `not_applicable: both endpoints and all frontend changes are read-only. No state changes, so no audit entry. Logs record only incident id, row count and duration, never evidence values.`
- State-changing paths: none.
- Audit and safe logging decision: as above.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: no ingestion schema change. The new response
  contracts are `incident-difference.v1` and `incident-similar.v1`. Rows are capped at five
  and three. Values are existing allowlisted fields (`deployment_id`, `event_code`,
  `service`). No raw message, attribute or route.
- Redaction and external-egress decision: nothing new leaves the system. The analysis
  context sent to the LLM is unchanged.

### Operational safety

- Status: `not_applicable: read-only queries with no fault injection, retries or background jobs. Rollback is reverting the commit.`
- Retry/idempotency, fault-injection controls and rollback: as above.

## Probe findings

- `backend/sentinel/incidents/analysis.py` - `incident_deployments()` returns member and
  dependency releases from `DEPLOYMENT_LOOKBACK` before the start to the last window.
  `build_incident_context()` samples at most 20 technical records from the incident window.
  A comparison therefore needs its own counting query, not the sample.
- `backend/sentinel/incidents/root_cause_engine.py` - the first step already names the root
  service's latest release. The new sentence repeats the fact where the chart is, it does
  not replace the step.
- `backend/sentinel/models/telemetry.py` - `TechnicalEvidence` has `deployment_id`,
  `event_code`, `severity`, `duration_ms`, `service` and no route field, by design
  ("no raw message or attributes").
- `backend/sentinel/telemetry_pipeline/storage.py` - `purge_expired_events` deletes
  `TelemetryEvent`, `TechnicalEvidence` and `DeploymentEvent` after
  `RAW_TELEMETRY_RETENTION_DAYS` (default 3).
- `frontend/src/components/dashboard/IncidentWorkspace.vue` - the timeline is rendered
  inside the closed `details.incident-record`.
- `frontend/src/components/dashboard/IncidentMetricPanel.vue` - passes one `marker`
  (incident start) to `MetricChart`.
- `frontend/src/components/dashboard/HoverChart.vue` - has a single `mark`. Not changed
  here.
- `specs/interactive-overview/` (draft) - range comparison by metric on the overview.
  It is a different question (which metric moved) from this one (which release or code
  the bad records come from), so the two contracts stay separate.
- `specs/observability-gaps-plan/` (active) - item 3 plans deploy markers on all charts.
  This spec delivers the incident chart part and the reusable `markers` prop.

## Rejected alternatives

| Option | Why not |
|---|---|
| Compute "what is different" from the 20 sampled context records | The sample prefers errors and both ends of the incident, so shares would be biased |
| Add the comparison to the incident detail response | Makes every detail load pay for a counting query; the block can load lazily |
| Store a release and difference summary on the incident | Needs a model change and a migration; the user chose the "no longer kept" message instead |
| Send similar incidents to the LLM | Changes the analysis contract and egress; out of scope |

## API and data contract

- Endpoint(s): `GET /api/incidents/v1/<uuid:incident_id>/difference/`,
  `GET /api/incidents/v1/<uuid:incident_id>/similar/`
- `incident-difference.v1`:
  `{schema_version, incident_id, retained, services, incident_window: {start, end, records, bad},
  normal_window: {start, end, records, bad}, short_window: null | "incident" | "normal",
  rows: [{dimension: "deployment_id" | "event_code" | "service", value, incident_share,
  normal_share, incident_count, normal_count}]}`. Shares are 0-1 floats rounded to three
  places. `incident_share` is among the incident's bad records, `normal_share` among all
  normal-window records. Rows are ordered by `incident_share - normal_share`.
- `incident-similar.v1`: `{schema_version, incident_id, lead_metric,
  incidents: [{id, root_service, started_at, resolved_at, duration_minutes, status,
  severity, resolved_by: "system" | "person" | null}]}`. `lead_metric` is null when the
  incident has none.
- Query parameters: `environment`, `service` (or `*`) and `language`, validated by the
  existing `IncidentActionSerializer`, as incident detail takes them.
- Compatibility: additive. No existing response changes.

## Impact analysis

- Changed: two read views and routes, two helpers, incident page sections, chart markers,
  timeline copy.
- Possibly affected: `incident-timeline.ts` users (the incident page only), `MetricChart`
  users (only the incident panel passes `markers`).
- Risk: the difference query on a busy workspace. Mitigated by the indexed filter, two
  bounded windows and database-side counting. Each read logs its duration
  (`incident_difference_read`, `incident_similar_read`) instead of a timing test, which
  would be flaky in CI.
- Recommendation: implement in the task order: releases and timeline first (frontend only),
  then the two endpoints.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-12 | No route-level comparison in v1 | Evidence is allowlisted without routes; privacy promise |
| 2026-12-12 | Two lazy endpoints instead of extending incident detail | Keeps detail fast and contracts separate |
| 2026-12-12 | Release line muted and dashed, not orange | Orange is reserved for "outside normal" |
| 2026-12-12 | Spec approved as proposed; open questions resolved with the proposals | User approval |
| 2026-12-12 | Normal share is among all normal records, not bad ones | Avoids a false "100 % vs 0 %" when the normal hour had no bad records |
| 2026-12-12 | Similar incidents read at most 10 candidates; no title field, root service and severity instead | Bounded cost; incidents have no stored title |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `backend/.ai/README.md`, `backend/.ai/queryset-authorization.md`, `backend/.ai/drf-viewsets.md`
- `frontend/.ai/README.md`, `frontend/.ai/project-conventions.md`
