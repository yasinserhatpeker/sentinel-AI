---
slug: isolation-forest-external-validation
title: Isolation Forest external validation and advisory analysis
author: Yasin Serhat Peker
area: ml
status: done
created: 2026-11-26 16:12
updated: 2026-12-05 10:09
---

# Tasks — Isolation Forest external validation and advisory analysis

## Phase 0 — Probe and gates

- [x] Read applicable rules and current training, evaluation and LLM implementation.
- [x] Record blocking decisions in `design.md`.
- [x] Record baseline: 96-sample active inventory model, about 30 features, fit-row threshold calibration; fault evaluations vary by service.

## Phase 1 — Implement

- [x] Reduce redundant inputs and add chronological normal calibration with diagnostics.
- [x] Add a strict, read-only external dataset evaluation adapter and regression tests.
- [x] Research and document public dataset mappings and limitations.
- [x] Add optional free-tier Gemini incident analysis adapter and tests.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Detector and provider tests | `auto:backend-tests` | 23 focused Django tests passed on 26 November 2026. |
| External adapter tests | `auto:external-tests` | Synthetic ZIP adapter test passed; RE1-OB five-service read-only run recorded in `docs/external-model-validation.md`. |
| Full backend regression | `auto:backend-suite` | `docker compose exec -T -w /app-local api python manage.py test --verbosity 1`: 94 tests passed on 26 November 2026. |
| Public data review | `manual:dataset-review` | Proxy semantics and latency units documented; independent dataset still needed for an unbiased accuracy claim. |

- [x] Record every automatic command result and local model activation outcome in `docs/external-model-validation.md`.

## Extension — healthier training and more observations

- [x] Inspect live `features.v2` completeness and out-of-range error rates by service.
- [x] Start an eight-hour, 30-second-interval bounded real demo workload; verify initial ticks have no failures.
- [x] Filter incomplete and unhealthy training candidates; add focused regression coverage.
- [x] Record chronological normal validation diagnostics in new model artifacts.
- [x] Rebuild, run backend suite and compare inactive new models to current active models on existing labels.
- [x] Verify new telemetry accumulation and record actual counts and evaluation limits.

### Verification record, 26 November 2026

- `docker compose exec -T -w /app-local api python manage.py test demo.tests.test_isolation_forest demo.tests.test_model_readiness --verbosity 1`: 14 tests passed after rebuilding API, worker and beat.
- `docker compose exec -T -w /app-local api python manage.py test --verbosity 1`: 95 tests passed.
- Local workload: 12 cycles, 132 successful operations, zero failures; two genuine new `features.v2` windows per service observed by 18:15 UTC. Eight-hour run continues in the background.
- Recovered ten previously unmaterialized, real aggregate-backed windows per service without rewriting existing feature rows. Eligible counts increased to 206/198/191/202/201 for orders/payments/inventory/notifications/reporting. A second training review showed no labelled improvement, so active models remained unchanged.
- Retrospective unambiguous-label comparison and per-service activation decisions are recorded in `docs/external-model-validation.md`. Orders and inventory retain their earlier active artifacts; payments, notifications and reporting use version 1.4.0.

## Extension — temporal leakage and data diversity

- [x] Review real normal candidate distribution across UTC days and workload request volumes.
- [x] Add disjoint-day fitting, threshold calibration and validation with rolling-history purge.
- [x] Add regression coverage for day boundaries and fallback evidence.
- [x] Compare inactive candidates to active models on existing labels and record day support.
- [x] Document additional real workload collection strategy and remaining external-validity limits.
- [x] Add a bounded varied workload profile and test its traffic limits.

### Verification record, 26 November 2026

- `docker compose exec -T -w /app-local api python manage.py test demo.tests.test_isolation_forest demo.tests.test_model_readiness --verbosity 1`: 17 tests passed.
- `docker compose exec -T -w /app-local api python manage.py test --verbosity 1`: 98 tests passed.
- `PYTHONPATH=workload python3 -m unittest workload/test_runner.py`: six tests passed.
- All five version 1.5.0 candidates used `utc_day_purged_60m` with 45–46 later normal validation windows. Inventory added one false alert in the retrospective labelled comparison; no version 1.5.0 artifact was activated. See `docs/external-model-validation.md`.
- New `varied` workload started with 11 successful operations and zero failures. Eight-hour completion and later traffic phases remain to be observed; no accuracy claim is based on them yet.

## Extension — prospective controlled faults

- [x] Review fault control, ground truth, baseline scoring and training exclusion paths.
- [x] Exclude propagated fault/recovery windows from every service's normal candidates.
- [x] Freeze active model versions and pre-register new fault settings.
- [x] Run bounded local fault experiment(s), verify telemetry and complete feature windows.
- [x] Compare frozen Isolation Forest and rule baseline decisions without tuning to results.
- [x] Correct runtime-expiry and recovery-boundary labels and exclude cross-service contaminated evaluation controls.
- [x] Prevent active, unlabelled fault windows from entering normal training candidates.
- [x] Run 102 backend regression tests after the fault and training-exclusion fixes.
- [x] Compare frozen active and inactive model decisions on a second round of three fresh, milder faults; both detected 3/3 fully observed fault windows and alerted on 0/6 clean service-windows. Keep candidates inactive because this small round shows no advantage. See `docs/prospective-fault-validation.md`.

## Extension — later-day normal data

- [x] Add a read-only common-window detector comparison with complete-source and model activation/creation guards; score an optional trained candidate in memory. Six focused tests passed; live active/baseline comparison recorded in `docs/detector-comparison-2026-11-27.md`. No qualifying new candidate exists yet.
- [x] Add a read-only per-service feature and data-quality audit, including five-minute coverage, per-input missingness, six-hour traffic periods, active artifact inputs and provisional fit selection reasons. Two focused command tests passed; initial live audit recorded in `docs/model-feature-audit-2026-11-27.md`.
- [x] Add a read-only report of eligible normal rows by UTC day and the model's actual fit/calibration/validation split. `python manage.py model_data_growth --start 2026-11-17T00:00:00Z` reports 62 fit rows and a closed gate for orders/payments/inventory at 07:39 UTC; command performs no writes.
- [x] Exclude the 60-minute rolling-history period after any fault or recovery label from every service's normal fit/calibration/validation rows; boundary regression passed and the corrected gate closed. Three provisional inactive artifacts were retired. Full backend suite: 103 tests passed.
- [ ] Collect enough new complete real-service windows to move historical normal days into fitting while preserving at least 40 later-day validation windows and two fit days.
- [ ] Train an inactive candidate only after the data gate; compare on independent later normal windows and pre-registered new fault configurations before considering activation.
- [ ] Once the gate passes, compare the three preregistered input variants on fit/calibration days, freeze one candidate and threshold, then run the independent later-day normal and four prospective fault checks. The current data gate prevents this experiment now.
- [ ] Continue the varied workload for eight hours after the current 12-hour run ends; verify its actual start, source completeness and power continuity.
- [x] Add and verify a read-only comparison command that previews the three preregistered inputs on fit rows and fits them in memory only when the existing clean-data gate opens. Report calibration normal alerts without using the validation day or faults to select a variant. Thirteen focused tests passed; live preview and closed gate recorded in `docs/feature-variant-preview-2026-11-27.md`.
- [x] Add bounded, local-only aggregate/feature gap repair using retained real events; preserve complete historical features and decisions. Fifteen focused tests passed; six minute aggregates and five feature rows repaired from real 28 November events, and a repeat changed zero rows. Seven sparse windows remained incomplete.
- [x] Add and exercise a read-only complete-window freshness monitor for all demo services; report raw-traffic lag separately from missing complete features. Live check was healthy at 06:34 UTC; a bounded five-minute local watcher logs changes and raises a Mac notification on a new stale state.

Verification note: 15 focused telemetry/task/repair tests passed. The broader local `config.test_settings` run executed 116 tests with one unrelated auth fixture failure: that disposable configuration forces MD5 password hashing while `test_active_superuser_can_log_in_with_bcrypt_password_and_refresh_cookie` expects bcrypt. The repair and monitoring tests passed in that run.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- A newly trained model records a compact feature set, chronological calibration split, threshold and held-out normal alert rate; old artifacts remain scoreable. → `auto:backend-tests`
- Training and offline benchmarking reject incompatible or empty feature coverage instead of reporting misleading accuracy. → `auto:backend-tests`
- Offline public evaluation fits on disjoint runs and reports support, confusion counts, precision, recall, F1 and mapping coverage without writing training or telemetry tables. → `auto:external-tests`
- A documented public dataset can be obtained and its mapping limitations are explicit; no test labels influence threshold selection. → `manual:dataset-review`
- Optional Gemini provider returns only validated advisory JSON from bounded redacted evidence; provider failures do not alter incident status or detection decisions. → `auto:backend-tests`
- Existing backend regression stays green. → `auto:backend-suite`
- Collect enough new complete real-service windows to move historical normal days into fitting while preserving at least 40 later-day validation windows and two fit days.
- Train an inactive candidate only after the data gate; compare on independent later normal windows and pre-registered new fault configurations before considering activation.
- Once the gate passes, compare the three preregistered input variants on fit/calibration days, freeze one candidate and threshold, then run the independent later-day normal and four prospective fault checks. The current data gate prevents this experiment now.
- Continue the varied workload for eight hours after the current 12-hour run ends; verify its actual start, source completeness and power continuity.
