---
slug: otlp-runtime-signals
title: Complete CPU, memory, database and task-failure signals on the OTLP path
author: Yasin Serhat Peker
area: telemetry
status: done
created: 2026-12-05 09:19
updated: 2026-12-09 10:35
---

# Tasks — Complete CPU, memory, database and task-failure signals on the OTLP path

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Resolve open questions 1–3 and confirm the pending gates in `design.md`.
- [x] Record verification baselines (2026-12-05 holdout, below).

## Phase 1 — Implement

- [x] Find and fix why `docker_stats` exports CPU and memory only for notifications-api.
- [x] Move the `database-slowdown` delay into the database.
- [x] Add the database query count feature and its guard.
- [x] Zero-fill queue counters when the service reported queue metrics.
- [x] Align `_measured_fault_effect` with the OTLP signals.
- [x] Tests for zero-filling, the query count and the effect check.
- [x] Collect fresh clean traffic, retrain candidates, rerun the holdout with traffic (trained 2026-12-09 03:13 local, activated by the user 2026-12-09, holdout 05:29–06:46 UTC).

## Phase 2 — Verification record

Baseline: holdout 2026-12-05 02:25–03:41 UTC, candidates trained 2026-12-05.

| Fault | Service | Candidate windows caught | Measured effect verified |
|---|---|---|---|
| high_latency | payments-api | 2/2 | yes |
| error_burst | notifications-api | 2/2 | yes |
| database_slowdown | inventory-api | 2/2 | no |
| queue_backlog | reporting-worker | 1/2 | yes |
| cpu_spike | orders-api | 2/2 | no |
| database_load | inventory-api | 2/2 | no |
| memory_pressure | payments-api | 0/2 | no |
| task_failure | reporting-worker | 0/2 | no |

Informal totals: recall 11/16 ≈ 0.69, precision 1.0, F1 ≈ 0.81.

| Criterion | Tag | Evidence |
|---|---|---|
| Counter zero-fill, query count, guard, effect check | `auto:test` | New tests in `test_feature_pipeline`, `test_isolation_forest`, `test_detector_comparison`; passed 2026-12-05 |
| Backend suite | `auto:test` | `python manage.py test demo` in an isolated compose project with locally generated migrations: 185 tests OK, 2026-12-05 |
| Demo service tests | `auto:test` | `python -m unittest common.test_fault common.test_telemetry` in inventory-api: 11 tests OK, 2026-12-05 |
| Compose config | `auto:check` | `docker compose config -q` OK, 2026-12-05 |
| CPU and memory for all five services | `manual:api` | After the collector restart (06:24 UTC), every complete `features.v3` window from 06:25 to 07:00 UTC has both values for all five services (34/34). Full hour: 2026-12-09 06:21–07:21 UTC, 11/11 complete `features.v3` windows per service have both values (55/55, 100%) |
| Database slowdown measured | `manual:api` | `database_slowdown` on inventory-api, 400 ms, 06:45 UTC: `db_query_p95_ms` 6.5 → 407.2 ms (threshold baseline + 25 ms), 2026-12-05 |
| Database load measured | `manual:api` | `database_load` on inventory-api, 50 queries, 06:55 UTC: `db_query_count` 452 → 4746 (threshold baseline + 100); `db_query_p95_ms` 5.1 → 4.6 as expected, 2026-12-05 |
| Failed tasks zero in clean windows | `manual:api` | inventory-api clean windows 06:35–06:50 UTC show `failed_task_count` 0.0, 2026-12-05 |
| Measured effect, 8 fault kinds | `manual:api` | `compare_fault_detectors --start 2026-12-09T05:29:00Z --end 2026-12-09T07:00:00Z`: `measured_effect_verified` true for all 8 (cpu_spike, high_latency, memory_pressure, database_slowdown, database_load, error_burst, queue_backlog, task_failure), 2026-12-09 |
| Retrained models, F1 and recall per service | `manual:api` | `show_model_scores --start 2026-12-09T05:29:22Z`, the five retrained models now active: orders-api F1 1.00 recall 1.00; payments-api F1 0.67 recall 0.50 (FP 0); inventory-api F1 1.00 recall 1.00; notifications-api F1 1.00 recall 1.00; reporting-worker F1 1.00 recall 1.00. Total recall 7/8 = 0.875, precision 1.0, F1 ≈ 0.93, against the 2026-12-05 baseline recall ≈ 0.69, precision 1.0, F1 ≈ 0.81. Static threshold recall 0.625; median/MAD recall 1.0 with 2 false alarms, 2026-12-09 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: otlp-runtime-signals` (checked on `core-development`, 2026-12-09).
