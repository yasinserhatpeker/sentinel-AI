---
slug: memory-pressure-detection
title: Detect memory pressure that the Isolation Forest models miss
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-09 13:35
updated: 2026-12-09 16:50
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
- [x] Turkish presentation output, added 2026-12-09 at the user's request: `show_model_scores --training`, `show_model_scores --summary` and `show_external_scores` print Turkish text, metric names and number formats (0,883, %1,6, 1.419) by default; `--lang en` keeps the English wording. Shared wording lives in `demo/management/commands/_report_text.py` (an underscore module, so Django does not list it as a command). Backend suite 270 tests OK.
- [x] Readable layout, added 2026-12-09 at the user's request: the three presentation outputs open with a ruled title block, list data volume and settings as one aligned `label : value` line each, separate pooled rows with a rule, and wrap long metric lists without splitting a name. Backend suite 270 tests OK.
- [x] Simpler external command, added 2026-12-09: the 80 result JSON files of the pre-registered final run (protocol commit `e02884e`, 480 KB, counts and field names only, no raw data or host paths) are stored in `backend/demo/detection/external_results/final-e02884e/`, and `show_external_scores` reads them by default, so `manage.py show_external_scores` needs no mount. A test checks that the stored run reproduces the documented pooled totals. Backend suite 268 tests OK.
- [x] Data volume in the test tables, added 2026-12-09: `--summary` ends with a "Data used" line (services, fault experiments, test windows split into fault and normal, normal windows the models were trained on, metrics per window); `show_external_scores` prints a "Data used" line per dataset (service models, fault cases, test windows, metrics per window) and models, cases and windows per subset. A training-period F1 was tried and dropped: on 2026-12-05 most labelled fault windows lacked request, CPU and memory measurements, so only 11 of 31 complete fault windows had a measured fault effect, too few for a fair score. Training data is reported as held-out false-alert rates instead. Backend suite 267 tests OK.
- [x] Readable presentation views, added 2026-12-09 at the user's request: `show_model_scores --training` prints one table row per active model (fit windows, inputs, calibration and validation alerts with rates, all-service totals), the training range, inputs in plain words and the single-metric guards, without scoring. `show_model_scores --summary` prints one F1 row per service per method and a pooled Precision/Recall/F1/caught/missed/false-alert table, and says so when the range has no eligible fault windows. Backend suite 267 tests OK.
- [x] Presentation terminal output, added 2026-12-09 at the user's request: `show_model_scores --features` also prints each model's training-data split and its calibration and validation alert counts and rates (clean held-out days, so these are false-alert rates; no fault labels exist there). New read-only `show_external_scores <results folder> [--variant A|B]` summarises the stored RCAEval and PetShop results per subset and pooled, with dataset links and the robust z-score baseline; its live output reproduces `docs/detection/external-validation.md` exactly (RCAEval F1 0.883, 388/430; PetShop F1 0.768, 60/68). Backend suite 264 tests OK.
- [x] `show_model_scores` reports precision and false-positive rate, pooled totals across services, `--features` (training range, inputs, guards) and `--candidate MODEL_VERSION` to score a trained model next to the active one without activating it (added 2026-12-09 at the user's request).
- [x] Rerun the eight-fault holdout with order traffic. Ran 2026-12-09 13:45–15:01 (10:45–12:01 UTC), all eight experiments completed, all started after the candidates were created (10:42 UTC).
  - Same windows, `show_model_scores --candidate` for all five services: candidates and active models are identical, pooled TP 6, FN 1, FP 0, precision 1.000, recall 0.857, F1 0.923. Static threshold F1 0.727, Median/MAD F1 0.933 with one false alert.
  - payments-api `memory_pressure` was caught by both this time (11:45 UTC, `isolation_forest.outlier`): memory reached only 81.6 MB, with p95 latency 130 ms, so the multivariate model flagged it on its own. This run therefore does not show the guard's benefit; the evidence for it remains the 12-08/12-09 replay (both earlier `memory_pressure` runs flagged only by the guard).
  - The one miss is inventory-api `database_load` (11:35 UTC window, `db_query_count` 1,632 against about 120 normally), missed by both the active model and the candidate. Out of scope for this spec; recorded as a follow-up.
- [x] Holdout with the active 1.6.0 models, 2026-12-09 12:10–13:31 UTC (15:10–16:31 Turkey), all eight experiments completed. `show_model_scores --summary --start 2026-12-09T12:10:00Z --end 2026-12-09T13:40:00Z`: 6 scored fault windows from 6 experiments. Isolation Forest caught 6/6 (precision 1.000, recall 1.000, F1 1.000), static threshold 4/6 (F1 0.800), Median/MAD 5/6 (F1 0.909). payments-api `memory_pressure` caught.
  - Not scored by the comparison rule (the injected metric must move in a complete primary window): orders-api `cpu_spike` (CPU did not rise by 5 points) and reporting-worker `queue_backlog` (no queue depth increase in the window). The active model still raised alarms in those windows (orders-api 12:55 and 13:00, reporting-worker 12:50 UTC), but they are not counted.
  - No normal window survived the fault-history embargo, so precision here only shows that no alarm fell on a scored normal window; false-alert evidence remains the held-out calibration and validation rates (1.9% and 0.6%).
- [x] Ask the user to approve activation. Approved 2026-12-09 ("Evet, etkinleştir"). All five 1.6.0 candidates activated at 12:05 UTC in one transaction with `activate_model`; the previous 1.5.0 models are `retired` and kept for rollback (inventory-api if-fc32b238, notifications-api if-01932ffa, orders-api if-9baabe02, payments-api if-ad402c7e, reporting-worker if-3c45d023). The api, worker and beat containers already run detector 1.6.0.

## Phase 2 — Verification record

Baseline: models activated 2026-12-09, holdout 05:29–06:46 UTC. Recall 7/8, precision
1.0, F1 ≈ 0.93; payments-api F1 0.67, recall 0.50.

| Criterion | Tag | Evidence |
|---|---|---|
| Memory spike flagged | `auto:test` | `RelativeMemoryGuardTests` (6 tests) pass; 3 of them fail on the previous detector code, 2026-12-09 |
| Drift not flagged | `auto:test` | `test_slow_growth_and_restart_drop_are_not_memory_anomalies`, `test_restart_refill_in_training_does_not_widen_the_guard` pass, 2026-12-09 |
| Backend suite | `auto:test` | `python manage.py test demo --settings=config.test_settings` with `backend/` mounted: 257 tests OK (baseline 251), 2026-12-09 |
| Per-service F1 and recall | `manual:api` | Candidate = active on every service: inventory-api 0.667 (1/2), notifications-api, orders-api, payments-api (2/2), reporting-worker 1.000. Pooled F1 0.923, recall 0.857, 2026-12-09 |
| No false positives, calibration rate | `manual:api` | Holdout: 0 false positives for the candidates (1 normal window). Calibration and validation alert counts unchanged against the active models. Replay 12-08/09: one guard alert outside faults (reporting-worker deployment, single window, no incident), 2026-12-09 |
| Activation approved | `manual:api` | User approved; five models active since 2026-12-09 12:05 UTC |
| Score report command | `auto:test` | `test_fault_score_commands`: 8 tests pass, 5 new ones fail on the previous command. Backend suite 262 tests OK. Live run on the 2026-12-09 holdout reproduces recall 7/8, precision 1.000, F1 0.933, 2026-12-09 |

- [x] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: memory-pressure-detection`.
