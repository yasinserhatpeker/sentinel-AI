---
slug: final-evaluation
title: Reproducible final evaluation of detection, incident separation and root-cause findings
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-11 10:25
updated: 2026-12-11 10:40
---

# Design — Reproducible final evaluation of detection, incident separation and root-cause findings

## Approach

- **Protocol first.** `docs/evaluation/protocol.md` lists the frozen versions (active model
  versions per service, `incident-correlation.v4`, `sentinel-root-cause-engine.v1`,
  `features.v2`/`v3`), the data (archive names and MD5 sums, holdout run IDs), metrics,
  intervals and commands. It is committed before the first scored run; the report prints the
  protocol commit and refuses to mix runs made under different configurations.
- **Engine ranking.** `rank_services(onset, deviations)` returns services with an onset in the
  order `choose_root` uses (onset, then largest change, then robust score, then name), then
  the members without one. `choose_root` becomes its first element, so the product root does
  not change.
- **RCAEval engine scorer.** Reuses `rcaeval_llm.case_minutes` and `case_context`
  (1-minute medians, pre-injection baseline, `MAX_DECISIONS`) with no sampling: every case of
  an archive. Per case it records the true root, the ranking and the rank of the true root.
  AC@k is the share of cases with the true root in the top k; Avg@5 the mean of AC@1..AC@5.
  Intervals: 95% percentile bootstrap over cases, 2,000 resamples, fixed seed.
- **Ablations and baselines.** Same contexts: earliest-onset only (ties by name), largest
  change only, robust score only, and random ranking reported as its expected AC@k
  (k / number of services). No parameter is tuned on these cases.
- **Live holdouts.** `run_full_fault_holdout --gap-minutes 80`, eight faults per run. Scoring
  reuses `show_model_scores --summary` (with normal windows, which the 80-minute gap now
  keeps) and `show_analysis_accuracy` (incident, finding root, incidents without a fault).
  Rates get Wilson 95% intervals; runs are pooled only under the same protocol commit.
- **Report.** `final_evaluation_report --archives DIR --runs RUN_IDS --out docs/evaluation/`
  writes `results.md` and `results.json`, read-only. Tables: detection (external, as already
  published, and live), incident separation, root cause (live and RCAEval), ablations, limits.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: reads stored local experiments, decisions,
  incidents and features in the demo environment, and public archives kept outside the
  repository (RCAEval, CC BY 4.0). Writes only report files under `docs/evaluation/`.
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: management commands only; no endpoint or screen`

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: none in the database. Live holdouts use the existing fault-injection
  command, unchanged.
- Audit and safe logging decision: reports hold aggregate figures, service names of the demo
  topology and public dataset case names only.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: no telemetry schema change.
- Redaction and external-egress decision: no network access; no external LLM call.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: the holdout runs only in the
  local demo environment, as today; scorers are read-only and repeatable.

## Probe findings

- `docs/detection/external-validation.md` — detection already has a pre-registered external
  run (RCAEval four subsets, PetShop); it is cited, not re-run.
- `sentinel/detection/benchmarks/rcaeval_llm.py` — `case_minutes`/`case_context` build the
  engine input per case; `sample_cases` caps at 60 for LLM cost, not needed without an LLM.
- `sentinel/detection/evaluation.py` — `_evaluable_labels` drops normal windows within 60
  minutes of a fault; the 80-minute gap keeps them.
- `docs/project/milestones.md` — final milestone 24.12.2026 needs scenario-based evaluation,
  limits and result tables.

## Rejected alternatives

| Option | Why not |
|---|---|
| Sample RCAEval cases with a new seed | Without LLM cost every case can be scored; sampling only widens intervals |
| Run published RCA methods ourselves | Large effort, their preprocessing differs; cited figures with caveats are enough |
| Score on the 2026-12-10 holdout | It motivated correlation v4 and the engine rule |

## API and data contract

- Endpoint(s): none.
- Event/schema fields: `results.json` with `protocol_commit`, per-table rows and intervals.
- Query parameters and response shape: command options only.
- Compatibility: additive; existing commands unchanged.

## Impact analysis

- Changed: engine gains `rank_services`; two read-only commands; docs.
- Possibly affected: `choose_root` callers (correlation, finding, benchmark) — same root by
  construction, covered by tests.
- Risk: a protocol change after a run silently mixing results; the report refuses mixed commits.
- Recommendation: approve with the open questions answered, freeze after tonight's run.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-11 | Opened as draft while the 80-minute holdout runs | Final milestone 24.12.2026 and the paper need reproducible, interval-backed figures |
| 2026-12-11 | User approved the spec with all four recommendations (three runs, freeze after the candidate decision, cited baselines in a separate table, LLM history note only) | Answers to open questions 1-4 |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`
- `docs/detection/external-validation.md`, `docs/project/milestones.md`
