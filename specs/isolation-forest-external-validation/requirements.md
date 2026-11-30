---
slug: isolation-forest-external-validation
title: Isolation Forest external validation and advisory analysis
author: Yasin Serhat Peker
area: ml
status: active
verification: full
created: 2026-11-26 16:12
updated: 2026-11-26 16:12
branches: core-development
---

# Isolation Forest external validation and advisory analysis

## Problem

The current service model fits about 30 features to roughly 50–100 local normal windows and derives its alert threshold from the same rows. Its local fault scores do not prove generalization to outside systems. Public datasets have different units and schemas. The incident analyst currently supports only a configured paid API endpoint.

## Scope

**In:** Reduce redundant detector inputs; calibrate with later normal windows; retain model/version evidence; provide a read-only, labelled public benchmark adapter with explicit mapping and no database writes; document suitable public benchmarks; support an opt-in free-tier LLM provider using bounded technical context.

**Out:** Promises of universal accuracy, training on labelled fault windows, automatic model activation, automatic remediation, uploading raw public datasets or private logs to an LLM.

**Existing behaviour preserved:** Local environment and service scope, controlled fault evaluation, existing model artifacts, explicit activation and advisory-only incident results.

## Training data and model quality extension

The next normal-data collection round must report eligible five-minute features per UTC day and the exact chronological fit/calibration/validation split that a new inactive artifact would use. Do not treat additional fault windows as healthy training samples or promote a model merely because it detected a few injected faults. A new local candidate should wait for at least 100 fit rows from two UTC days, at least 20 later calibration rows and at least 40 still-later validation rows; at least 90/20/40 of those rows respectively must contain all five source minutes. The current split algorithm must keep calibration and validation separate. The collection report is read-only and must not activate a model.

Because `features.v2` includes rolling history through the previous 12 five-minute windows, exclude the fault and recovery windows plus the following 60 minutes from every service's normal fit, calibration and validation candidates. The exclusion applies across services in the same environment. Existing inactive models trained before this correction remain inactive and must not be promoted.

The local normal candidate pool contains incomplete five-minute windows and unlabelled high-error periods, including error rates above 100%. The model must not learn these as healthy behaviour. Collect additional genuine service activity through the bounded workload runner; do not synthesize telemetry rows or import incompatible public benchmark metrics into local training. Train a new artifact from quality-filtered windows, keep a later chronological normal validation segment separate from fitting and calibration when there are enough samples, and compare to active artifacts on existing labelled fault windows before any activation. Report sample counts and the limits of the evidence.

- [x] Exclude incomplete and unhealthy normal candidates before training and readiness counts; retain fault/recovery exclusion. → `auto:backend-tests`
- [x] Persist an independent chronological normal validation alert rate for sufficiently large local histories. → `auto:backend-tests`
- [x] Bounded real workload increases stored eligible observations, with no synthetic inserts. → `manual:local-workload`
- [x] Compare new and current artifacts on the same unambiguous labelled fault windows and activate only if the evidence supports it. → `manual:local-evaluation`

## Overfitting and temporal leakage extension

Repeated windows from the same local workload session can make a simple last-20%-of-rows validation look stronger than future performance. When enough distinct UTC days exist, fit, threshold calibration and normal-only validation must use disjoint day blocks, with an embargo of at least the longest rolling feature history (60 minutes) at boundaries. The model artifact must record the split strategy and support counts. If day blocks cannot meet the minimum fit/calibration counts, use the existing window split and identify its weaker evidence explicitly. Additional data should come from varied real local workload periods; no copied rows or public proxy metrics enter local training.

- [x] Use disjoint day blocks and a 60-minute purge where sufficient normal observations exist. → `auto:backend-tests`
- [x] Record split strategy, day coverage and normal validation support with each new artifact. → `auto:backend-tests`
- [x] Compare day-split candidates against active models without activating on an internal validation rate alone. → `manual:local-evaluation`
- [x] Offer bounded, reproducible low/medium/high local HTTP workload periods so new normal windows cover several traffic levels without inventing metric rows. → `auto:workload-tests`

## Prospective fault holdout extension

New controlled faults must be evaluated after model versions and fault parameters are fixed, without training or threshold tuning on their labels. A fault in one service can propagate through dependencies while the varied workload runs, so its active and recovery windows must be excluded from normal training candidates for every local service. The fault run must record actual metric coverage and complete five-minute windows; zero-signal or incomplete experiments are inconclusive rather than model misses. Compare active Isolation Forest with the existing rule baselines on the same labelled windows. Keep production and external data untouched.

- [x] Exclude all service scopes during any local fault/recovery truth window. → `auto:backend-tests`
- [x] Freeze active model IDs, scenarios and thresholds before prospective experiments. → `manual:experiment-record`
- [x] Run at least one bounded new fault with real telemetry and report complete-window confusion counts and measured signal. → `manual:experiment-record`
- [x] Exclude normal evaluation windows overlapping another service's fault or recovery so dependency effects cannot become false-positive or true-negative evidence. → `auto:backend-tests`
- [x] Exclude windows from active, not-yet-labelled faults during concurrent retraining. → `auto:backend-tests`
- [x] Compare frozen active and inactive models on a second round of fresh, milder faults, with full-window support and clean normal controls. → `manual:experiment-record` (`docs/prospective-fault-validation.md`, Round 2: 3/3 detections and 0/6 clean-window alerts for each; candidates remain inactive)

## Acceptance criteria

- [ ] A newly trained model records a compact feature set, chronological calibration split, threshold and held-out normal alert rate; old artifacts remain scoreable. → `auto:backend-tests`
- [ ] Training and offline benchmarking reject incompatible or empty feature coverage instead of reporting misleading accuracy. → `auto:backend-tests`
- [ ] Offline public evaluation fits on disjoint runs and reports support, confusion counts, precision, recall, F1 and mapping coverage without writing training or telemetry tables. → `auto:external-tests`
- [ ] A documented public dataset can be obtained and its mapping limitations are explicit; no test labels influence threshold selection. → `manual:dataset-review`
- [ ] Optional Gemini provider returns only validated advisory JSON from bounded redacted evidence; provider failures do not alter incident status or detection decisions. → `auto:backend-tests`
- [ ] Existing backend regression stays green. → `auto:backend-suite`

## Affected areas

| Area | Planned change |
|---|---|
| Detection | Feature selection, chronological calibration, saved diagnostics |
| Offline evaluation | Dataset mapping, strict validation and metrics |
| Incident analysis | Optional free-tier Gemini adapter and provider documentation |
| Documentation | Dataset sources, limitations and reproducible commands |

## Open questions

None blocking. A public benchmark is used for reproducible external evaluation; a future user-supplied dataset can be added through the same adapter.
