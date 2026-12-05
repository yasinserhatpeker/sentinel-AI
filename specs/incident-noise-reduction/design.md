---
slug: incident-noise-reduction
title: Fewer false incidents through active-model precedence, two-window confirmation and automatic resolution
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-05 14:15
updated: 2026-12-05 17:42
---

# Design — Fewer false incidents through active-model precedence, two-window confirmation and automatic resolution

## Approach

1. **Counting decision.** For each scored feature (service window), `counting_decision()`
   returns the `isolation_forest` decision when one exists. Otherwise it returns the
   preferred baseline decision, using today's priority (static threshold before median/MAD,
   higher severity first). Only the counting decision decides whether a window is anomalous
   for incidents. Stored decisions are not changed.
2. **Confirmation.** `correlate_window(t)` takes the counting anomalies of window t. For each:
   - if an `open` or `investigating` incident of the same service or a dependency was seen
     within 15 minutes, it joins as today;
   - otherwise it opens an incident only when the same service has a counting anomaly at
     t − 5 min or t + 5 min. The adjacent decision is linked first, then the current one.
     Checking both sides makes out-of-order and repeated delivery give the same result.
     The existing one-membership-per-feature rule keeps it idempotent.
3. **Automatic resolution.** `resolve_quiet_incidents(environment, now)` runs right after
   correlation in `materialize_completed_telemetry_features`. For each `open` incident, each
   member service needs three consecutive completed windows after `last_seen_at` with a
   counting decision that is normal. If all services qualify, the incident becomes
   `resolved`, `resolved_at` is the end of the third window, and an `auto_resolved` timeline
   event with actor `system` records the rule and the windows. It runs under the same
   per-environment advisory lock as correlation, so it cannot race a new membership.
4. **Version.** New incidents get `incident-correlation.v2`. Existing incidents keep their
   version and are resolved by the same rule (open question 2).
5. **Report command.** `incident_noise_report --hours 24 [--environment local]` reads stored
   decisions and replays both rule sets in memory: v1 (any anomaly opens, no resolution)
   and v2. It prints incidents opened, incidents resolved and anomalous windows ignored by
   precedence or by confirmation. It writes nothing.
6. **Interface.** `IncidentWorkspace.vue` maps `auto_resolved` to "Servis normale döndü, olay
   kapandı" and shows the actor `system` as "Sentinel".

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: Uses existing incident, membership,
  timeline and decision rows. No new data and no retention change.
- Migration required: no. `status`, `resolved_at`, `correlation_version` and the free-form
  `event_type` (24 characters) already exist.

### Authentication and query visibility

- Status: `not_applicable: no endpoint, permission or query scope change; the existing incident API already returns status and timeline`

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: correlation (existing) and the new automatic resolution, both inside
  the Celery five-minute task, scoped by environment.
- Audit and safe logging decision: every automatic resolution writes an `auto_resolved`
  timeline event with actor `system`, the rule name, the services and the window starts.
  No telemetry values or personal data are logged.

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry schema, ingestion or egress change`

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: correlation and resolution are
  idempotent and serialized by the existing advisory lock. Rollback is a code revert; already
  resolved incidents stay resolved and a new anomaly opens a new incident. Fault injection is
  unchanged.

## Probe findings

- `backend/demo/incidents.py` — `correlate_window` keeps every anomalous decision and prefers
  one per feature by detector priority. A baseline anomaly therefore opens an incident even
  when the active model scored the window as normal. No automatic resolution exists.
- `backend/demo/detection/service.py` — every window gets `static_threshold` and `median_mad`
  decisions; `isolation_forest` only when the service has an active model.
- Live stack, 2026-12-05 14:00 — no active model (last `isolation_forest` decision
  2026-12-04 19:30). Last 24 h: 1520 decisions, 217 anomalous (median/MAD 204, static 13), 10
  incidents opened, none resolved. 83 incidents open in total, oldest 2026-11-19. Per service,
  27 of 54 anomalous runs last one window. A three-normal-window rule would resolve 56 of the
  83 open incidents now.
- `frontend/src/components/dashboard/IncidentWorkspace.vue` — timeline maps `opened`,
  `anomaly_linked` and `status_changed`; other types show raw.

## Rejected alternatives

| Option | Why not |
|---|---|
| Change `is_anomaly` in the detectors | Rewrites model output and breaks traceability and fault scoring |
| Turn off the baseline detectors | They are the only fallback without an active model |
| A separate Celery beat entry for resolution | Resolution must follow the scoring of the same window; one task keeps the order |
| Time-based closing (for example after one hour) | Closes incidents of services that are still unscored or failing |

## API and data contract

- Endpoint(s): none changed.
- Event/schema fields: timeline `event_type` gains `auto_resolved` with details
  `{"rule": "three_normal_windows", "services": [...], "windows": [...]}`.
- Command: `incident_noise_report --hours <1-168> [--environment <name>]`, JSON output.
- Compatibility: v1 incidents remain readable; the API shape is unchanged.

## Impact analysis

- Changed: incident correlation, the five-minute task, one new command, one timeline label.
- Possibly affected: dashboard incident counts and the overview text that counts open
  incidents (expected to fall), the incident analysis flow (works on any incident).
- Risk: a real but short fault (one window) no longer opens an incident. It is still visible
  as an orange window on the service page.
- Recommendation: implement before the Tuesday retraining so the new model is shown with the
  new rules.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-05 | Accuracy figures are not shown in the dashboard | User decision; shown in the terminal during the presentation |
| 2026-12-05 | `investigating` incidents stay with the operator | User approval of open question 1 |
| 2026-12-05 | Already open incidents are resolved by the new rule | User approval of open question 2 |
| 2026-12-05 | Two-window confirmation and three-window resolution; demo faults last 10 minutes | User approval of open question 3 |
| 2026-12-05 | Correlation and resolution run per workspace; the advisory lock key includes the workspace | Workspaces landed before this spec (`saas-workspaces-signup`); the five-minute task already runs once per workspace |
| 2026-12-05 | The quiet-run search covers 24 hours after the last anomaly | The first live run over the 84-incident backlog exceeded the task's 20-second soft limit and retried once; the bound keeps the task cheap. An incident with no quiet run in that time stays with the operator |
| 2026-12-05 | `auto_resolved` details list windows per service with their decision IDs | Traceability invariant; the design's flat `windows` list could not name which service a window belonged to |
| 2026-12-05 | A decision already linked to an incident cannot confirm a new one | A one-window anomaly right after an operator closes an incident must wait for its own second window |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`, `backend/.ai/testing.md`
- `docs/incidents/correlation.md`
