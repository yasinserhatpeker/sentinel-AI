---
slug: final-evaluation
title: Reproducible final evaluation of detection, incident separation and root-cause findings
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-11 10:25
updated: 2026-12-11 13:15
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
- [x] `final_evaluation_report` (read-only) writing `results.md` and `results.json` from `--run START,END` ranges and `benchmark_rcaeval_engine --json` files; Wilson intervals; seen subsets listed last; tests. `show_analysis_accuracy` now also counts faults with their own incident.
- [ ] Generate `docs/evaluation/results.md` from the frozen runs and the five archives.
- [x] Limits section (`docs/evaluation/limits.md`) and LLM history note (`docs/evaluation/llm-history.md`), linked from `results.md` and `docs/README.md`; seen and unseen data apart.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Engine ranking deterministic, root first | `auto:test` | `manage.py test sentinel --settings=config.test_settings`: 325 OK, 2026-12-11 |
| RCAEval scorer, all cases, no network | `auto:test` | `sentinel.tests.benchmarks.test_rcaeval_engine` in the same run; real archives pending |
| Report rebuilds tables, writes nothing to the database | `auto:test` | `sentinel.tests.incidents.test_final_evaluation_report`; full suite 330 OK, 2026-12-11 |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: final-evaluation`.
