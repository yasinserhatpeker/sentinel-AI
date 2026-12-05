---
slug: otlp-runtime-signals
title: Complete CPU, memory, database and task-failure signals on the OTLP path
author: Yasin Serhat Peker
area: telemetry
status: active
created: 2026-12-05 09:19
updated: 2026-12-05 10:04
---

# Design — Complete CPU, memory, database and task-failure signals on the OTLP path

## Approach

1. **Container metrics.** Compose mounts the `telemetry/` folder instead of the single
   config file, so a restarted collector always reads the current config. The CPU and memory
   allowlist in `otlp_ingestion.py` stays unchanged.
2. **Database slowdown.** The fault runs `SELECT pg_sleep(<delay>)` before each
   application query, inside a database span (decided 2026-12-05). The
   database span then measures the slowdown, whatever language the service is in.
3. **Database load.** Add a per-window database query count, the event total of
   `db.query.duration` as a nullable `db_query_count` column. It is listed in
   `EXTRA_FEATURE_FIELDS`, outside the `features.v2` lag/rolling names. Add it to
   `MODEL_FEATURE_NAMES` and `UNIVARIATE_GUARD_MINIMUM_DELTAS`. The `database_load`
   measured-effect check reads the count instead of the p95.
4. **Event-driven counters.** In `_base_feature_defaults`, `failed_task_count`,
   `queue_enqueue_count` and `queue_dequeue_count` become 0 when the service has any
   queue aggregate in the window. They stay null when it has none. The univariate
   guard then calibrates from clean zeros, so any failed task exceeds it.
5. **Evaluation.** Update `_measured_fault_effect` field choices to match.
6. **Re-measure.** Collect fresh clean traffic, retrain candidates, run
   `run_full_fault_holdout` with order traffic running, and record F1 and recall.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: Existing `TelemetryEvent`,
  `TelemetryAggregate` and `TelemetryFeature` tables. No new raw data and no change to
  retention.
- Migration required: yes, one nullable `TelemetryFeature.db_query_count` column.
  Generated locally per environment, never committed. Existing rows stay null.

### Authentication and query visibility

- Status: `not_applicable: no endpoint, permission or query-scope change`

### Mutation, audit and logging

- Status: `not_applicable: no new state-changing path. Feature materialization already writes the same rows`

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: Container metrics keep the existing two
  allowlisted names. The query count is one numeric field per service window, with no
  new dimensions. It is a base column, shared by all feature schema versions, and joins
  `MODEL_FEATURE_NAMES`.
- Redaction and external-egress decision: Unchanged. `db.statement` and
  `db.query.text` stay deleted in the collector.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: The fault change stays in
  the demo middleware behind the existing fault-control endpoint The delay runs as `SELECT pg_sleep(...)` on the
  same connection only while the fault is active.
  Collector changes roll back by reverting the config. No model is activated.

## Probe findings

- `TelemetryEvent` since 2026-12-04 19:41 UTC: `runtime.cpu.usage` and
  `runtime.memory.usage` exist only for `notifications-api`. All five services have
  `db.query.duration`, `http.server.*` and `queue.*`.
- The collector logs `Could not parse docker containerStats … context canceled` for
  some containers every scrape. A separate debug-only collector showed `docker_stats`
  still produces CPU and memory for all five services, so these errors are not the cause.
- **Root cause (2026-12-05):** compose mounted `collector-config.yaml` as a single file.
  The collector started at 2026-12-04 19:34 UTC; the config was then edited to allow
  all five services. The edit replaced the file, and a single-file bind mount keeps the
  old copy, so the collector kept the old filter that allowed only notifications-api.
  A restart restored all five. Compose now mounts the `telemetry/` folder.
- `features.v3` during the holdout: `db_query_p95_ms` is populated (2–9 ms).
  `cpu_average` and `memory_average_mb` are null except for notifications-api.
  `failed_task_count` is null except in failure windows (189, 17).
- `demo-services/common/middleware.py`: `database-slowdown` sleeps in
  `execute_wrapper` before the driver call. `database-load` runs extra
  `pg_sleep(0.002)` queries.
- `isolation_forest.calibrate_univariate_guards` skips a field with no observed values,
  so a counter that is always null in training gets no guard.

## Rejected alternatives

| Option | Why not |
|---|---|
| Re-enable the direct sender for CPU and memory | Defeats `otlp-ingestion`: monitored code would carry our sender again |
| Activate the current candidates as they are | Blind to memory and task failures, and `promotion_review` is unmet |
| Lower the database-load effect threshold on p95 | A sub-millisecond p95 move is noise, not a measured effect |

## API and data contract

- Endpoint(s): unchanged.
- Event/schema fields: no new event names. New feature field `db_query_count`.
- Query parameters and response shape: unchanged.
- Compatibility: Existing feature rows keep their values. Zero-filling applies to
  windows materialized after the change. Older windows can be re-materialized locally.

## Impact analysis

- Changed: collector mount, demo fault middleware, feature materialization, model
  feature list, evaluation effect check.
- Possibly affected: rule detectors that read `failed_task_count` (0 instead of null
  is below every threshold), and dependency summaries (unchanged fields).
- Risk: Zero-filling a counter for a service without a queue worker would invent data.
  Fill only when the service has queue aggregates in the window.
- Recommendation: Implement in the order of the approach steps, then re-measure.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-05 | Keep the 2026-12-05 candidates trained, not active | Signal gaps above and unmet promotion gate |
| 2026-12-05 | `db_query_count` as a nullable column | Rules, guards and the effect check read it like other base fields |
| 2026-12-05 | Database-side `pg_sleep` for `database-slowdown` | Visible to any language's database instrumentation |
| 2026-12-05 | Two days of fresh data before the rerun | `promotion_review` needs two UTC days |
| 2026-12-05 | Mount `telemetry/` as a folder | A single-file mount kept a stale collector config |
| 2026-12-05 | `db_query_count` stays out of `BASE_FEATURE_FIELDS` | Adding it there would rename the `features.v2` lag/rolling contract |

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `backend/.ai/README.md`
- `specs/archive/2026-12-04-otlp-ingestion/`
