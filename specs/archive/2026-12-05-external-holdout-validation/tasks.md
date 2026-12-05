---
slug: external-holdout-validation
title: Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data
author: Yasin Serhat Peker
area: ml
status: done
created: 2026-12-05 11:12
updated: 2026-12-05 14:10
---

# Tasks — Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data

## Phase 0 — Probe and gates

- [x] Read applicable rules and the current benchmark adapter.
- [x] Record all blocking decisions in `design.md`.
- [x] Resolve open questions 1–4 (2026-12-05).
- [x] Record verification baselines (backend suite, current RE1-OB report reproduces).

## Phase 1 — Implement

- [x] Add `--subset` with archive prefix, metric file name and service lists. Keep RE1-OB the default.
- [x] Build training windows from the pre-injection part of all cases in the training repetitions.
- [x] Add `--rotate` with leave-one-repetition-out folds (five for RE1, three for RE2).
- [x] Add the all-case pre-injection false-alert measure.
- [x] Add synthetic-archive tests for subset selection, fold separation and defaults.
- [x] Add the PetShop reader, field mapping and `benchmark_petshop` command with synthetic-file tests.
- [x] Download RE1-SS, RE1-TT, RE2-SS and RE2-TT outside the repository after approval. Check MD5 sums.
- [x] Download the PetShop repository outside this repository after approval. Record its commit.
- [x] Structure dry run: count cases, windows and mapped fields without scoring. Resolve the RE2 layout and PetShop length assumptions.
- [x] Commit the frozen protocol.
- [x] Final run, once per subset. Record the output verbatim.
- [x] Update `docs/detection/external-validation.md`.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Baseline before changes | `auto:test` | `manage.py test demo --settings=config.test_settings`: 176 tests OK (2026-12-05) |
| Default RE1-OB report unchanged | `auto:test` | Old module from `HEAD` and new module on the synthetic RE1-OB archive: JSON reports identical (2026-12-05 11:28) |
| Subset, fold separation, structure-only, PetShop reader | `auto:test` | `manage.py test demo --settings=config.test_settings`: 189 tests OK (2026-12-05 11:31, again after the `simple_*` change) |
| Archives match Zenodo MD5 | `auto:check` | RE1-SS `d2b15cbd3bb3cf6ec5f3cc65f7fac225`, RE1-TT `48a26925ce47fd4bcfbedbae4f31475b`, RE2-SS `bd747a8fc7c5be00c613e13fbf9dd74b`, RE2-TT `a7fbcd1ada406067dcc50771ae398408`: all equal to the record (2026-12-05) |
| PetShop source | `auto:check` | `git rev-parse HEAD` = `2e96f937c4c044b8b4aad03217592cd52e66db5d` (2026-12-05) |
| Structure dry run | `auto:check` | `--structure-only` for 20 RCAEval services and 4 PetShop scenarios, no fitting or scoring; counts in `design.md` (2026-12-05) |
| Reporting additions | `auto:test` | `manage.py test demo --settings=config.test_settings`: 194 tests OK (2026-12-05 12:08) |
| Variant B selection on RE1-OB (exploratory set only) | `manual:run` | `benchmark_rcaeval RE1-OB.zip --rotate --contamination {0.01,0.02,0.05,0.10}` for 5 services. Mean F1 0.613 / 0.645 / 0.784 / 0.896, mean all-case false-alert rate 0.035 / 0.044 / 0.068 / 0.106, robust z baseline mean F1 0.869–0.880. 0.10 chosen by the rule (2026-12-05 12:12) |
| Protocol frozen | `manual:review` | Commit `e02884e` (`Spec: external-holdout-validation`) approved by the user and made before the first independent run (2026-12-05 12:16) |
| Final run | `manual:run` | `benchmark_rcaeval --rotate` for 20 services and `benchmark_petshop` for 4 scenarios × 5 nodes, variants A and B, built from `e02884e`, run once: 80 JSON reports, no error. Raw reports kept outside the repository. Per-service record below (2026-12-05) |
| Backend suite | `auto:test` | `manage.py test demo --settings=config.test_settings`: 194 tests OK (2026-12-05 12:08) |
| Results document | `manual:review` | `docs/detection/external-validation.md` → "Independent validation on unseen data" (2026-12-05 12:28) |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: external-holdout-validation`.

### Final run record (pooled over rotation folds)

#### Variant A (contamination 0.05)

| Data | Service / node | TP | FP | FN | TN | Precision | Recall | F1 (95% interval) | Detected cases | Pre-injection false-alert rate | Baseline F1 |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| RE1-SS | `carts` | 24 | 0 | 1 | 25 | 1.000 | 0.960 | 0.980 (0.94–1.00) | 24 / 25 | 0.048 | 0.980 |
| RE1-SS | `catalogue` | 25 | 4 | 0 | 21 | 0.862 | 1.000 | 0.926 (0.86–0.98) | 25 / 25 | 0.056 | 0.980 |
| RE1-SS | `orders` | 25 | 0 | 0 | 25 | 1.000 | 1.000 | 1.000 (1.00–1.00) | 25 / 25 | 0.024 | 1.000 |
| RE1-SS | `payment` | 19 | 3 | 6 | 22 | 0.864 | 0.760 | 0.809 (0.65–0.92) | 19 / 25 | 0.048 | 0.816 |
| RE1-SS | `user` | 25 | 3 | 0 | 22 | 0.893 | 1.000 | 0.943 (0.89–1.00) | 25 / 25 | 0.072 | 0.980 |
| RE1-TT | `ts-auth-service` | 33 | 5 | 12 | 40 | 0.868 | 0.733 | 0.795 (0.65–0.91) | 19 / 25 | 0.049 | 0.785 |
| RE1-TT | `ts-order-service` | 34 | 0 | 10 | 45 | 1.000 | 0.773 | 0.872 (0.75–0.97) | 21 / 25 | 0.053 | 1.000 |
| RE1-TT | `ts-route-service` | 44 | 5 | 1 | 40 | 0.898 | 0.978 | 0.936 (0.88–0.98) | 24 / 25 | 0.049 | 0.968 |
| RE1-TT | `ts-train-service` | 41 | 8 | 4 | 37 | 0.837 | 0.911 | 0.872 (0.79–0.95) | 22 / 25 | 0.067 | 0.957 |
| RE1-TT | `ts-travel-service` | 39 | 9 | 6 | 36 | 0.812 | 0.867 | 0.839 (0.75–0.93) | 22 / 25 | 0.098 | 0.932 |
| RE2-SS | `carts` | 30 | 4 | 6 | 32 | 0.882 | 0.833 | 0.857 (0.73–0.95) | 15 / 18 | 0.189 | 0.690 |
| RE2-SS | `catalogue` | 36 | 7 | 0 | 29 | 0.837 | 1.000 | 0.911 (0.86–0.97) | 18 / 18 | 0.094 | 1.000 |
| RE2-SS | `orders` | 33 | 10 | 3 | 26 | 0.767 | 0.917 | 0.835 (0.75–0.92) | 18 / 18 | 0.194 | 0.769 |
| RE2-SS | `payment` | 28 | 10 | 8 | 26 | 0.737 | 0.778 | 0.757 (0.64–0.86) | 14 / 18 | 0.194 | 0.911 |
| RE2-SS | `user` | 22 | 8 | 14 | 28 | 0.733 | 0.611 | 0.667 (0.48–0.82) | 11 / 18 | 0.106 | 0.923 |
| RE2-TT | `ts-auth-service` | 27 | 0 | 9 | 36 | 1.000 | 0.750 | 0.857 (0.69–0.96) | 14 / 18 | 0.044 | 0.783 |
| RE2-TT | `ts-order-service` | 36 | 5 | 0 | 31 | 0.878 | 1.000 | 0.935 (0.87–1.00) | 18 / 18 | 0.083 | 0.973 |
| RE2-TT | `ts-route-service` | 36 | 4 | 0 | 32 | 0.900 | 1.000 | 0.947 (0.89–1.00) | 18 / 18 | 0.050 | 0.947 |
| RE2-TT | `ts-train-service` | 36 | 0 | 0 | 36 | 1.000 | 1.000 | 1.000 (1.00–1.00) | 18 / 18 | 0.056 | 1.000 |
| RE2-TT | `ts-travel-service` | 36 | 2 | 0 | 34 | 0.947 | 1.000 | 0.973 (0.94–1.00) | 18 / 18 | 0.044 | 0.973 |
| PetShop high_traffic | `PetSearch_AWS::ECS::Fargate` | 28 | 3 | 4 | 5 | 0.903 | 0.875 | 0.889 (0.84–0.94) | 8 / 8 | – | 0.839 |
| PetShop high_traffic | `lambdastatusupdater_AWS::Lambda::Function` | 18 | 0 | 6 | 6 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 6 / 6 | – | 0.703 |
| PetShop high_traffic | `payforadoption_AWS::ECS::Container` | 18 | 0 | 6 | 6 | 1.000 | 0.750 | 0.857 (0.74–0.96) | 6 / 6 | – | 0.619 |
| PetShop high_traffic | `petInfo_AWS::DynamoDB::Table` | 6 | 0 | 2 | 2 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 2 / 2 | – | 0.857 |
| PetShop high_traffic | `petlistadoptions_AWS::ECS::Fargate` | 3 | 0 | 13 | 4 | 1.000 | 0.188 | 0.316 (0.00–0.72) | 1 / 4 | – | 0.316 |
| PetShop low_traffic | `PetSearch_AWS::ECS::Fargate` | 21 | 0 | 11 | 8 | 1.000 | 0.656 | 0.792 (0.72–0.88) | 8 / 8 | – | 0.638 |
| PetShop low_traffic | `lambdastatusupdater_AWS::Lambda::Function` | 20 | 1 | 4 | 5 | 0.952 | 0.833 | 0.889 (0.86–0.94) | 6 / 6 | – | 0.718 |
| PetShop low_traffic | `payforadoption_AWS::ECS::Container` | 12 | 1 | 12 | 5 | 0.923 | 0.500 | 0.649 (0.41–0.80) | 5 / 6 | – | 0.718 |
| PetShop low_traffic | `petInfo_AWS::DynamoDB::Table` | 6 | 1 | 2 | 1 | 0.857 | 0.750 | 0.800 (0.75–0.86) | 2 / 2 | – | 0.800 |
| PetShop low_traffic | `petlistadoptions_AWS::ECS::Fargate` | 0 | 0 | 16 | 4 | 0.000 | 0.000 | 0.000 (0.00–0.00) | 0 / 4 | – | 0.000 |
| PetShop temporal_traffic1 | `PetSearch_AWS::ECS::Fargate` | 4 | 0 | 4 | 2 | 1.000 | 0.500 | 0.667 (0.67–0.67) | 2 / 2 | – | 0.545 |
| PetShop temporal_traffic1 | `lambdastatusupdater_AWS::Lambda::Function` | 6 | 0 | 2 | 2 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 2 / 2 | – | 0.545 |
| PetShop temporal_traffic1 | `payforadoption_AWS::ECS::Container` | 5 | 1 | 3 | 1 | 0.833 | 0.625 | 0.714 (0.67–0.75) | 2 / 2 | – | 0.714 |
| PetShop temporal_traffic1 | `petInfo_AWS::DynamoDB::Table` | 4 | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 (1.00–1.00) | 1 / 1 | – | 1.000 |
| PetShop temporal_traffic1 | `petlistadoptions_AWS::ECS::Fargate` | 1 | 0 | 3 | 1 | 1.000 | 0.250 | 0.400 (0.40–0.40) | 1 / 1 | – | 0.000 |
| PetShop temporal_traffic2 | `PetSearch_AWS::ECS::Fargate` | 4 | 0 | 4 | 2 | 1.000 | 0.500 | 0.667 (0.40–0.86) | 2 / 2 | – | 0.545 |
| PetShop temporal_traffic2 | `lambdastatusupdater_AWS::Lambda::Function` | 6 | 0 | 2 | 2 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 2 / 2 | – | 0.769 |
| PetShop temporal_traffic2 | `payforadoption_AWS::ECS::Container` | 7 | 0 | 1 | 2 | 1.000 | 0.875 | 0.933 (0.86–1.00) | 2 / 2 | – | 0.857 |
| PetShop temporal_traffic2 | `petInfo_AWS::DynamoDB::Table` | 3 | 0 | 1 | 1 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 1 / 1 | – | 0.857 |
| PetShop temporal_traffic2 | `petlistadoptions_AWS::ECS::Fargate` | 2 | 0 | 2 | 1 | 1.000 | 0.500 | 0.667 (0.67–0.67) | 1 / 1 | – | 0.000 |

#### Variant B (contamination 0.10)

| Data | Service / node | TP | FP | FN | TN | Precision | Recall | F1 (95% interval) | Detected cases | Pre-injection false-alert rate | Baseline F1 |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| RE1-SS | `carts` | 25 | 1 | 0 | 24 | 0.962 | 1.000 | 0.980 (0.94–1.00) | 25 / 25 | 0.088 | 0.962 |
| RE1-SS | `catalogue` | 25 | 5 | 0 | 20 | 0.833 | 1.000 | 0.909 (0.85–0.96) | 25 / 25 | 0.088 | 0.926 |
| RE1-SS | `orders` | 25 | 3 | 0 | 22 | 0.893 | 1.000 | 0.943 (0.89–1.00) | 25 / 25 | 0.072 | 1.000 |
| RE1-SS | `payment` | 19 | 4 | 6 | 21 | 0.826 | 0.760 | 0.792 (0.64–0.92) | 19 / 25 | 0.064 | 0.815 |
| RE1-SS | `user` | 25 | 3 | 0 | 22 | 0.893 | 1.000 | 0.943 (0.89–1.00) | 25 / 25 | 0.104 | 0.980 |
| RE1-TT | `ts-auth-service` | 40 | 6 | 5 | 39 | 0.870 | 0.889 | 0.879 (0.79–0.95) | 23 / 25 | 0.116 | 0.851 |
| RE1-TT | `ts-order-service` | 44 | 5 | 0 | 40 | 0.898 | 1.000 | 0.946 (0.90–0.99) | 25 / 25 | 0.098 | 0.957 |
| RE1-TT | `ts-route-service` | 45 | 12 | 0 | 33 | 0.789 | 1.000 | 0.882 (0.82–0.95) | 25 / 25 | 0.129 | 0.938 |
| RE1-TT | `ts-train-service` | 43 | 14 | 2 | 31 | 0.754 | 0.956 | 0.843 (0.77–0.93) | 24 / 25 | 0.120 | 0.947 |
| RE1-TT | `ts-travel-service` | 41 | 10 | 4 | 35 | 0.804 | 0.911 | 0.854 (0.77–0.93) | 23 / 25 | 0.147 | 0.911 |
| RE2-SS | `carts` | 32 | 5 | 4 | 31 | 0.865 | 0.889 | 0.877 (0.76–0.97) | 16 / 18 | 0.217 | 0.667 |
| RE2-SS | `catalogue` | 36 | 7 | 0 | 29 | 0.837 | 1.000 | 0.911 (0.86–0.97) | 18 / 18 | 0.139 | 0.986 |
| RE2-SS | `orders` | 35 | 11 | 1 | 25 | 0.761 | 0.972 | 0.854 (0.77–0.95) | 18 / 18 | 0.233 | 0.769 |
| RE2-SS | `payment` | 28 | 11 | 8 | 25 | 0.718 | 0.778 | 0.747 (0.64–0.85) | 14 / 18 | 0.278 | 0.878 |
| RE2-SS | `user` | 29 | 11 | 7 | 25 | 0.725 | 0.806 | 0.763 (0.66–0.86) | 15 / 18 | 0.156 | 0.923 |
| RE2-TT | `ts-auth-service` | 27 | 6 | 9 | 30 | 0.818 | 0.750 | 0.783 (0.64–0.89) | 14 / 18 | 0.117 | 0.783 |
| RE2-TT | `ts-order-service` | 36 | 10 | 0 | 26 | 0.783 | 1.000 | 0.878 (0.81–0.96) | 18 / 18 | 0.139 | 0.911 |
| RE2-TT | `ts-route-service` | 36 | 6 | 0 | 30 | 0.857 | 1.000 | 0.923 (0.86–0.99) | 18 / 18 | 0.100 | 0.947 |
| RE2-TT | `ts-train-service` | 36 | 1 | 0 | 35 | 0.973 | 1.000 | 0.986 (0.96–1.00) | 18 / 18 | 0.094 | 1.000 |
| RE2-TT | `ts-travel-service` | 36 | 2 | 0 | 34 | 0.947 | 1.000 | 0.973 (0.94–1.00) | 18 / 18 | 0.067 | 0.973 |
| PetShop high_traffic | `PetSearch_AWS::ECS::Fargate` | 29 | 4 | 3 | 4 | 0.879 | 0.906 | 0.892 (0.87–0.92) | 8 / 8 | – | 0.839 |
| PetShop high_traffic | `lambdastatusupdater_AWS::Lambda::Function` | 18 | 0 | 6 | 6 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 6 / 6 | – | 0.703 |
| PetShop high_traffic | `payforadoption_AWS::ECS::Container` | 18 | 0 | 6 | 6 | 1.000 | 0.750 | 0.857 (0.74–0.96) | 6 / 6 | – | 0.682 |
| PetShop high_traffic | `petInfo_AWS::DynamoDB::Table` | 7 | 0 | 1 | 2 | 1.000 | 0.875 | 0.933 (0.86–1.00) | 2 / 2 | – | 0.933 |
| PetShop high_traffic | `petlistadoptions_AWS::ECS::Fargate` | 3 | 0 | 13 | 4 | 1.000 | 0.188 | 0.316 (0.00–0.72) | 1 / 4 | – | 0.316 |
| PetShop low_traffic | `PetSearch_AWS::ECS::Fargate` | 23 | 1 | 9 | 7 | 0.958 | 0.719 | 0.821 (0.73–0.92) | 8 / 8 | – | 0.667 |
| PetShop low_traffic | `lambdastatusupdater_AWS::Lambda::Function` | 20 | 1 | 4 | 5 | 0.952 | 0.833 | 0.889 (0.86–0.94) | 6 / 6 | – | 0.718 |
| PetShop low_traffic | `payforadoption_AWS::ECS::Container` | 15 | 1 | 9 | 5 | 0.938 | 0.625 | 0.750 (0.50–0.91) | 5 / 6 | – | 0.810 |
| PetShop low_traffic | `petInfo_AWS::DynamoDB::Table` | 7 | 1 | 1 | 1 | 0.875 | 0.875 | 0.875 (0.86–0.89) | 2 / 2 | – | 0.800 |
| PetShop low_traffic | `petlistadoptions_AWS::ECS::Fargate` | 0 | 0 | 16 | 4 | 0.000 | 0.000 | 0.000 (0.00–0.00) | 0 / 4 | – | 0.000 |
| PetShop temporal_traffic1 | `PetSearch_AWS::ECS::Fargate` | 4 | 0 | 4 | 2 | 1.000 | 0.500 | 0.667 (0.67–0.67) | 2 / 2 | – | 0.667 |
| PetShop temporal_traffic1 | `lambdastatusupdater_AWS::Lambda::Function` | 6 | 0 | 2 | 2 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 2 / 2 | – | 0.875 |
| PetShop temporal_traffic1 | `payforadoption_AWS::ECS::Container` | 6 | 1 | 2 | 1 | 0.857 | 0.750 | 0.800 (0.67–0.89) | 2 / 2 | – | 0.714 |
| PetShop temporal_traffic1 | `petInfo_AWS::DynamoDB::Table` | 4 | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 (1.00–1.00) | 1 / 1 | – | 1.000 |
| PetShop temporal_traffic1 | `petlistadoptions_AWS::ECS::Fargate` | 1 | 0 | 3 | 1 | 1.000 | 0.250 | 0.400 (0.40–0.40) | 1 / 1 | – | 0.000 |
| PetShop temporal_traffic2 | `PetSearch_AWS::ECS::Fargate` | 6 | 0 | 2 | 2 | 1.000 | 0.750 | 0.857 (0.67–1.00) | 2 / 2 | – | 0.545 |
| PetShop temporal_traffic2 | `lambdastatusupdater_AWS::Lambda::Function` | 6 | 0 | 2 | 2 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 2 / 2 | – | 0.769 |
| PetShop temporal_traffic2 | `payforadoption_AWS::ECS::Container` | 8 | 0 | 0 | 2 | 1.000 | 1.000 | 1.000 (1.00–1.00) | 2 / 2 | – | 0.933 |
| PetShop temporal_traffic2 | `petInfo_AWS::DynamoDB::Table` | 3 | 0 | 1 | 1 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 1 / 1 | – | 0.857 |
| PetShop temporal_traffic2 | `petlistadoptions_AWS::ECS::Fargate` | 3 | 0 | 1 | 1 | 1.000 | 0.750 | 0.857 (0.86–0.86) | 1 / 1 | – | 0.000 |

Mapped fields: cpu_average,latency_p95_ms,memory_average_mb,request_count; {"error_rate": "availability.Average", "latency_p95_ms": "latency.p95", "request_count": "requests.Sum"} | PetShop availability scale: percent
