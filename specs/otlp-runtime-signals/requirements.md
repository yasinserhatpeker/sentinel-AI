---
slug: otlp-runtime-signals
title: Complete CPU, memory, database and task-failure signals on the OTLP path
author: Yasin Serhat Peker
area: telemetry
status: active
verification: full
created: 2026-12-05 09:19
updated: 2026-12-05 10:04
branches: fix/otlp-runtime-signals → main
---

# Complete CPU, memory, database and task-failure signals on the OTLP path

## Problem

All five demo services now report through OpenTelemetry (`otlp-ingestion`). A fault
holdout on 2026-12-05 (02:25–03:41 UTC, eight faults, real order traffic) showed that
several fault kinds cannot be seen in the five-minute feature windows:

- **CPU and memory.** `runtime.cpu.usage` and `runtime.memory.usage` arrive only for
  `notifications-api`. The other four services stopped reporting them on 2026-12-04
  19:41 UTC, when the direct sender was switched off. `cpu_average` and
  `memory_average_mb` are therefore null, the feature selector drops them, and the
  `memory_pressure` fault went undetected (0 of 2 windows).
- **Database slowdown.** The injected delay sleeps in Python before the driver call, so
  the OpenTelemetry database span does not contain it. `db_query_p95_ms` moved only
  from 2.9 to 8.6 ms, while request latency moved from 30 to 857 ms.
- **Database load.** Many short `pg_sleep(0.002)` queries do not move the per-query
  p95 (2.3 → 3.2 ms). The signal is the query count, which no feature carries.
- **Failed tasks.** `queue.failed_task_count` is emitted only when a task fails. In a
  clean window the feature is null instead of 0, so the univariate guard for
  `failed_task_count` is never calibrated. The `task_failure` fault (189 failed tasks)
  went undetected.

The candidate models trained on 2026-12-05 (not active) caught 11 of 16 fault windows
with no false alarm. Every miss maps to one of the gaps above. The official
`compare_fault_detectors` report could verify only two experiments, because its
measured-effect check reads the same missing fields.

## Scope

**In:**

- Restore container CPU and memory for every OTLP-monitored demo service.
- Make database faults visible in OTLP database spans and features.
- Report zero, not null, for event-driven counters when the service reported in the window.
- Align the evaluation's measured-effect check with the OTLP signals.
- Collect fresh data, retrain candidates and rerun the eight-fault holdout with traffic.

**Out:**

- Activating any model. Activation stays behind `promotion_review` and the user's decision.
- Changes to the ingestion endpoints, authentication or the OTLP key.
- Frontend changes.
- Reintroducing the direct sender.

**Existing behaviour preserved:** Allowlisted OTLP conversion, redaction, the
`features.v1`–`v3` contracts for existing fields, fault-injection isolation to the
local demo environment, and the promotion gate.

## Acceptance criteria

- [ ] Every OTLP demo service has non-null `cpu_average` and `memory_average_mb` in
      at least 95% of complete feature windows over one hour of traffic → `manual:api`
- [x] A `database_slowdown` fault raises `db_query_p95_ms` above baseline + 25 ms in a
      primary fault window → `manual:api`
- [x] A `database_load` fault raises `db_query_count` above its effect threshold → `manual:api`
- [x] `failed_task_count` is 0 in a clean window of a service that reported queue
      metrics, and null only when the service reported nothing → `auto:test`
- [x] Counter zero-filling and the database-load feature have unit tests → `auto:test`
- [x] Backend test suite passes → `auto:test`
- [x] `docker compose config -q` passes with the collector change → `auto:check`
- [ ] A rerun of `run_full_fault_holdout` with traffic marks measured effect verified for
      at least 7 of 8 fault kinds in `compare_fault_detectors` → `manual:api`
- [ ] Retrained candidates' F1 and recall are recorded per service in `tasks.md`,
      next to the 2026-12-05 baseline (recall ≈ 0.69, precision 1.0) → `manual:api`

## Affected areas

| Area | Planned change |
|---|---|
| `telemetry/collector-config.yaml` | Fix `docker_stats` coverage for all five services |
| `demo-services/common/middleware.py` | Database slowdown happens inside the database |
| `backend/demo/telemetry_ingestion.py` | Zero-fill event counters, database query count |
| `backend/demo/models.py` | Possibly one nullable feature column (see open question 1) |
| `backend/demo/detection/` | Model feature list and measured-effect check |
| `backend/demo/tests/` | Tests for the above |
| `specs/archive/2026-12-04-otlp-ingestion/` | Cross-reference only |

## Open questions

Resolved 2026-12-05 by the user:

1. Database load signal: a nullable `db_query_count` column on `TelemetryFeature`.
   The migration is generated locally per environment and never committed.
2. The `database-slowdown` fault runs a database-side `pg_sleep` per query.
3. Collect two UTC days of fresh clean traffic before retraining and the holdout rerun,
   so `promotion_review` can be met.
