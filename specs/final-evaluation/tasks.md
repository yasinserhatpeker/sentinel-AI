---
slug: final-evaluation
title: Reproducible final evaluation of detection, incident separation and root-cause findings
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-11 10:25
updated: 2026-12-11 11:05
---

# Tasks — Reproducible final evaluation of detection, incident separation and root-cause findings

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines (backend suite before the change: 320 OK on core-development, 2026-12-11).

## Phase 1 — Implement

- [x] `rank_services` in the engine; `choose_root` is its first element; tests.
- [x] Engine-only RCAEval scorer over all cases: AC@1/3, Avg@5, bootstrap intervals, ablations, random baseline; tests on a synthetic archive (`benchmark_rcaeval_engine`).
- [ ] `docs/evaluation/protocol.md` committed before any scored run (draft written with archive MD5 sums; detector versions filled at the freeze).
- [ ] RCAEval engine run on the five archives (after the running holdout ends, to keep CPU load off it).
- [ ] Freeze the model configuration (open question 2), then three 80-minute-gap holdouts.
- [ ] `final_evaluation_report` (read-only) writing `docs/evaluation/results.md` and `results.json`; tests.
- [ ] Limits section; seen and unseen data apart.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Engine ranking deterministic, root first | `auto:test` | `manage.py test sentinel --settings=config.test_settings`: 325 OK, 2026-12-11 |
| RCAEval scorer, all cases, no network | `auto:test` | `sentinel.tests.benchmarks.test_rcaeval_engine` in the same run; real archives pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: final-evaluation`.
