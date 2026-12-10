---
slug: fault-separation-analysis-accuracy
title: One incident per fault, working queue and CPU signals, and measured root-cause accuracy
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-10 08:56
updated: 2026-12-10 09:18
---

# Tasks — One incident per fault, working queue and CPU signals, and measured root-cause accuracy

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation (incidents, features, analysis,
      holdout, middleware).
- [x] Record all blocking decisions in `design.md`. All five gates confirmed after the
      user accepted the recommendations, 2026-12-10.
- [x] Record verification baselines: backend and frontend suite counts; accuracy baseline
      from the first run of the new command on the 2026-12-09 holdout.
- [x] CPU probe: emitted `runtime.cpu.usage` during a short `cpu_spike` on orders-api.

## Phase 1 — Implement

- [x] `show_analysis_accuracy` (read-only) with tests; record the baseline.
- [x] `run_full_fault_holdout --gap-minutes` with tests.
- [x] Correlation v3 with tests for the join and split cases.
- [x] LLM: temperature 0, schema on both providers, one retry on invalid output,
      `root_service` with validation, prompt v5, tests; optional frontend type.
- [ ] Queue peak: train `features.v3` candidates and compare with
      `show_model_scores --candidate` (no activation).
- [x] CPU: fix per the probe finding, or record why CPU stays unmeasurable.
- [ ] Spaced holdout with the fixes; run the accuracy command and `show_model_scores --summary`.
- [ ] Ask the user to approve activation of the v3 candidates, separately.

## Phase 1b — Grounded context (approved 2026-12-10)

- [x] Deviation, onset and edge fields in the context, with redaction tests (`test_grounded_context`). No new size test: the existing 24 000-byte check is unchanged and the deviation lists replace the full metric maps.
- [x] Check catalogue and prompt v6; consistency checks with retry tests.
- [x] Outdated-analysis flag in the API and dashboard, with tests.
- [x] Offline comparison command `compare_analysis_context` (raw v2 context and grounded v3 context, both under prompt v6), capped at 30 incidents, needs `--confirm-external-calls`, writes nothing.
- [ ] Score v6 on the spaced holdout with `show_analysis_accuracy`.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| One incident per fault | `auto:test`, `manual:api` | pending |
| Scorable normal windows | `manual:api` | pending |
| Correlation join and split | `auto:test` | `test_incidents`: 2 new tests fail on v2, pass on v3 |
| Queue peak in active features | `auto:test` | pending |
| CPU fault measured | `manual:api` | pending |
| Deterministic, schema-bound LLM with one retry | `auto:test` | `test_incidents`: retry, no retry on incomplete, reasoning-model temperature |
| `root_service` validated | `auto:test` | `test_incidents`: alias restored, outside alias rejected |
| Accuracy command | `auto:test`, `manual:api` | `test_analysis_accuracy` 4 OK; baseline recorded in design.md |
| Backend and frontend suites | `auto:test` | backend 291 OK (baseline 270); frontend 153 passed and build OK; demo-services 15 OK |
| Grounded context, consistency, outdated flag | `auto:test` | `test_grounded_context` 8 OK; `test_analysis_accuracy` comparison tests 2 OK; `incident-outdated.test.ts` 2 passed |
| CI checks | `auto:check` | pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: fault-separation-analysis-accuracy`.
