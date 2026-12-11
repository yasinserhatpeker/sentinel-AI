---
slug: fault-separation-analysis-accuracy
title: One incident per fault, working queue and CPU signals, and measured root-cause accuracy
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-10 08:56
updated: 2026-12-10 09:25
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
- [x] Queue peak: train `features.v3` candidates (no activation); IDs in the decision log.
- [x] Compare the candidates with `show_model_scores --summary --candidate …` on the spaced holdout.
- [x] CPU: fix per the probe finding, or record why CPU stays unmeasurable.
- [x] Spaced holdout with the fixes; run the accuracy command and `show_model_scores --summary`.
- [ ] Ask the user to approve activation of the v3 candidates, separately.

## Phase 1b — Grounded context (approved 2026-12-10)

- [x] Deviation, onset and edge fields in the context, with redaction tests (`test_grounded_context`). No new size test: the existing 24 000-byte check is unchanged and the deviation lists replace the full metric maps.
- [x] Check catalogue and prompt v6; consistency checks with retry tests.
- [x] Outdated-analysis flag in the API and dashboard, with tests.
- [x] Offline comparison command `compare_analysis_context` (raw v2 context and grounded v3 context, both under prompt v6), capped at 30 incidents, needs `--confirm-external-calls`, writes nothing.
- [x] Context v4 and prompt v7: harmful, sizeable deviations only, onset from them, cause-effect rules; comparison command retries provider 503s (tests in `test_grounded_context`, `test_analysis_accuracy`).
- [ ] Score v7 on the spaced holdout with `show_analysis_accuracy` (not tuned on it).

## Phase 1c — External LLM benchmark (approved 2026-12-10)

- [x] 1-minute RCAEval case reader for all services of a case, reusing the archive checks (`detection/rcaeval_llm.py`).
- [x] Context builder from a case, with the product's deviation rules and aliases; tests on a small synthetic archive (`test_rcaeval_llm`).
- [x] Rule baseline and `benchmark_rcaeval_llm` command (seeded stratified sample, cap 60, `--confirm-external-calls`, read-only); tests with a mocked provider.
- [ ] One run per archive with the frozen prompt; results in the decision log.

## Phase 1d — Deterministic root-cause engine (approved 2026-12-10; after `repository-layout-cleanup`, new branch)

- [x] Rule and check catalogue in `sentinel/incidents/root_cause_engine.py`; correlation and the benchmark read the rule. The prompt keeps its own check sentence, so prompt v7 and its measurements stay unchanged.
- [x] Templates `tr`/`en` and the finding builder; tests for determinism, evidence IDs, callers line and confidence bands.
- [x] API serves the engine finding for every incident; the dashboard shows it as plain advice with no method label or technical term; LLM answer shown on top when present and switched on.
- [x] `INCIDENT_LLM_ENABLED` (default false) gates the request action (403 `analysis_external_disabled`) and the task; tests that nothing is sent while off.
- [ ] LLM gets the engine finding; consistency check on `root_service`; disagreement shown as an alternative. Deferred: the external path is off by default (2026-12-11); done only if it is turned on.
- [x] Engine column in `show_analysis_accuracy`.
- [ ] Score the engine on the next spaced holdout and a new RCAEval seed.

## Phase 1e — Correlation v4 (approved 2026-12-10; after `repository-layout-cleanup`, new branch)

- [x] Root service recomputed on join; timeline event `root_changed` with a plain dashboard label; tests.
- [x] Dependency join only through a related member that is critical or anomalous in two windows of the last 15 minutes, read from counting decisions so window order does not matter; tests.
- [x] Single critical window opens an incident; tests.
- [x] Holdout gap allowed up to 90 minutes; `show_analysis_accuracy` reports incidents without a fault.
- [ ] New spaced holdout with `--gap-minutes 80` (about 12 hours); `show_analysis_accuracy` and `show_model_scores --summary` with the v3 candidates, now with normal windows in range.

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
