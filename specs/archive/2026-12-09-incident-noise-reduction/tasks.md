---
slug: incident-noise-reduction
title: Fewer false incidents through active-model precedence, two-window confirmation and automatic resolution
author: Yasin Serhat Peker
area: backend
status: done
created: 2026-12-05 14:15
updated: 2026-12-09 11:10
---

# Tasks — Fewer false incidents through active-model precedence, two-window confirmation and automatic resolution

## Phase 0 — Probe and gates

- [x] Read applicable rules, correlation, scoring and the timeline view.
- [x] Record all blocking decisions in `design.md`.
- [x] Resolve open questions 1–3 (approved 2026-12-05).
- [x] Record verification baselines (backend 217 tests, frontend 108 tests and build, 2026-12-05).

## Phase 1 — Implement

- [x] Counting decision with active-model precedence.
- [x] Two-window confirmation with out-of-order and repeated delivery.
- [x] Automatic resolution after three normal windows, timeline event, lock.
- [x] Run resolution in the five-minute task.
- [x] `incident_noise_report` command.
- [x] Timeline label and system actor in `IncidentWorkspace.vue`.
- [x] Tests, then update `docs/incidents/correlation.md`.
- [x] Live check, part 1: open-incident count before and after.
- [x] Live check, part 2: a 10-minute fault opens and later resolves one incident (run 2026-12-09).

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Active-model precedence | `auto:test` | `test_incident_noise` precedence and baseline-fallback tests pass, 2026-12-05 |
| Two-window confirmation, out-of-order and repeated delivery | `auto:test` | `test_two_adjacent_windows_open_one_incident_in_any_delivery_order`, `test_single_anomalous_window_opens_nothing`, updated `test_incidents` cases pass, 2026-12-05 |
| Join without confirmation | `auto:test` | `test_related_anomaly_joins_an_open_incident_without_confirmation` passes, 2026-12-05 |
| Automatic resolution, gaps, anomalies, investigating, 24-hour bound | `auto:test` | `test_three_normal_windows_resolve_an_open_incident_once`, `test_gap_anomaly_and_investigating_keep_incidents_open`, `test_quiet_run_is_searched_within_a_day_of_the_last_anomaly` pass, 2026-12-05 |
| Idempotent resolution | `auto:test` | Second `resolve_quiet_incidents()` returns 0 in the resolution test, 2026-12-05 |
| Read-only noise report | `auto:test` | `test_noise_report_replays_both_rules_and_writes_nothing` passes, 2026-12-05 |
| Suites, build, migrations | `auto:check` | Backend 226 tests OK; frontend 108 passed; `vue-tsc` clean; `vite build` OK; `makemigrations --check --dry-run`: No changes detected, 2026-12-05 |
| Timeline label and actor | `manual:ui` | Auto-resolved incident 9ab1aecd shows "Servis normale döndü, olay kapandı · Sentinel", 2026-12-05 17:41 |
| Live open-incident count | `manual:api` | Before deploy: 85 open, 2 resolved. After the first five-minute task: 1 open, 84 auto-resolved over time. `incident_noise_report --hours 24`: v1 opened 10 and resolved 0, v2 opened 5 and resolved 4, 2026-12-05 |
| 10-minute fault opens and resolves one incident | `manual:api` | 2026-12-09, no incident open beforehand: `high_latency` on payments-api, medium, 10 minutes (10:35:18–10:45:21 local). Exactly one incident (cbb1a255) opened, created 10:50:51 by `confirmed_two_windows` on orders-api (07:35 and 07:40 UTC windows, active model) with payments-api joined by `dependency_within_15m`. It resolved by itself at 11:00 with an `auto_resolved` timeline event by the system actor. Note: the root is the confirmed caller orders-api, not the faulted payments-api |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: incident-noise-reduction`.
