---
slug: external-holdout-validation
title: Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-05 11:12
updated: 2026-12-05 12:10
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
- [ ] Commit the frozen protocol.
- [ ] Final run, once per subset. Record the output verbatim.
- [ ] Update `docs/detection/external-validation.md`.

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

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: external-holdout-validation`.
