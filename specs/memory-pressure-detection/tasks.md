---
slug: memory-pressure-detection
title: Detect memory pressure that the Isolation Forest models miss
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-09 13:35
updated: 2026-12-09 15:30
---

# Tasks — Detect memory pressure that the Isolation Forest models miss

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines: `core-development` backend suite 251 tests OK, 2026-12-09.
- [x] Answer the open questions in `requirements.md`.

## Phase 1 — Implement

- [x] Add the relative memory guard, its level gate and its reason; bump `ISOLATION_FOREST_VERSION` to 1.6.0.
- [x] Tests: memory spike flagged with a memory reason; slow drift, restart drop and restart refill not flagged; restart refill in training does not widen the guard.
- [x] Retrain candidates for the five services on the active models' range (2026-12-05 to 2026-12-09 00:00 UTC).
- [x] `show_model_scores` reports precision and false-positive rate, pooled totals across services, `--features` (training range, inputs, guards) and `--candidate MODEL_VERSION` to score a trained model next to the active one without activating it (added 2026-12-09 at the user's request).
- [ ] Rerun the eight-fault holdout with order traffic.
- [ ] Ask the user to approve activation.

## Phase 2 — Verification record

Baseline: models activated 2026-12-09, holdout 05:29–06:46 UTC. Recall 7/8, precision
1.0, F1 ≈ 0.93; payments-api F1 0.67, recall 0.50.

| Criterion | Tag | Evidence |
|---|---|---|
| Memory spike flagged | `auto:test` | `RelativeMemoryGuardTests` (6 tests) pass; 3 of them fail on the previous detector code, 2026-12-09 |
| Drift not flagged | `auto:test` | `test_slow_growth_and_restart_drop_are_not_memory_anomalies`, `test_restart_refill_in_training_does_not_widen_the_guard` pass, 2026-12-09 |
| Backend suite | `auto:test` | `python manage.py test demo --settings=config.test_settings` with `backend/` mounted: 257 tests OK (baseline 251), 2026-12-09 |
| Per-service F1 and recall | `manual:api` | pending |
| No false positives, calibration rate | `manual:api` | pending |
| Activation approved | `manual:api` | pending |
| Score report command | `auto:test` | `test_fault_score_commands`: 8 tests pass, 5 new ones fail on the previous command. Backend suite 262 tests OK. Live run on the 2026-12-09 holdout reproduces recall 7/8, precision 1.000, F1 0.933, 2026-12-09 |

- [x] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: memory-pressure-detection`.
