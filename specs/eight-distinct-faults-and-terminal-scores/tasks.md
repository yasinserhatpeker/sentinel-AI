---
slug: eight-distinct-faults-and-terminal-scores
title: Eight distinct local faults and terminal detector scores
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-02 10:56
updated: 2026-12-02 10:56
---

# Tasks

## Phase 0 — Probe and gates

- [x] Read applicable rules and existing fault/evaluation implementation.
- [x] Record blocking decisions in design.
- [x] Record baseline: four types, existing common-window comparison.

## Phase 1 — Implement

- [x] Add four distinct local fault types and runtime effects.
- [x] Cover all eight in verifier and developer selector.
- [x] Add terminal score command with sample counts.
- [x] Add focused tests for runtime effects and score output.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Eight types | `auto:test` | `PYTHONPATH=demo-services python3 -m unittest common.test_fault -q`: 7/7. Django targeted fault/score tests: 14/14 (2026-12-02). |
| Verifier | `auto:test` | `docker exec sentinel-ai-api-1 python manage.py verify_fault_experiments --duration 15 --queue-jobs 12`: all 8 distinct types started, observed, stopped; all entered recovery (2026-12-02). New signal evidence: CPU 98.1%, DB query 130 ms, memory 156.9 MB, 12 failed task events. A follow-up failed task became `failed` in the report database after the task-state fix. |
| Terminal scores | `auto:test` | `docker exec sentinel-ai-api-1 python manage.py show_model_scores --start 2026-11-26T00:00:00Z`: all five services returned real results; orders-api F1 0.750, recall 0.600, TP 3/FN 2/FP 0 across five prior fault windows; no-score branch covered by targeted test (2026-12-02). |
| Frontend build | `auto:build` | `npm run build` passed on 2026-12-02. |

- [x] Record verification and limitation: combined 23-test run had one unrelated `demo_incidentmembership` missing-table error in isolated test database. The focused 14-test suite passed. Django choice-state migration is still required in local migration state per repository rules; no migration source file was generated.
