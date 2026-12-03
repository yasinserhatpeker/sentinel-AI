---
slug: eight-distinct-faults-and-terminal-scores
title: Eight distinct local faults and terminal detector scores
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-02 10:56
updated: 2026-12-02 10:56
---

# Design

## Approach

Add CPU work, extra real database queries, bounded memory allocation, and failed report tasks to the existing four. Keep all fault state in the audited local Redis control path. Compare detectors on the same completed and verified five-minute windows. The score command is read-only.

## Blocking decisions

### Data ownership and retention

- Status: confirmed
- Scope: Existing local FaultExperiment, telemetry and evaluation retention policies. No new persisted fields.
- Migration required: Django choice-state migration for four new FaultType values; no database column change. Per repository rule, agent does not generate migration files.

### Authentication and query visibility

- Status: confirmed
- Mutation remains super-admin only and environment `local`; score command runs locally in developer terminal.
- Denial behaviour: Existing serializer and validation reject unsupported service/type pairs.

### Mutation, audit and logging

- Status: confirmed
- Existing FaultExperiment records capture type, actor, seed, parameters and lifecycle. No raw payload logging.

### Telemetry contract and privacy

- Status: confirmed
- Existing telemetry.v1 metrics and five-minute feature fields are reused. No new external egress or personal data.

### Operational safety

- Status: confirmed
- Duration remains 15–600 seconds, one active/recovering experiment per service, bounded CPU work, query count and memory allocation. Restart or expiry clears runtime state; `stop` enters two-minute recovery.

## Probe findings

- Four original types are in `backend/demo/models.py`, `backend/demo/faults.py` and `demo-services/common/fault.py`.
- `backend/demo/detection/comparison.py` already calculates common-window F1 and recall.

## API and data contract

- Existing local fault endpoint adds four enum values: `cpu_spike`, `database_load`, `memory_pressure`, `task_failure`.
- Parameters: `burn_ms` 50–1000; `query_count` 10–100; `memory_mb` 8–64; `error_probability` 0.05–1, respectively.
- Response schema unchanged. New terminal command prints measured rows and `—` where no eligible fault window exists.

## Impact analysis

- Changed: Local fault controls, demo request/task paths, developer fault UI.
- Risk: Short smoke runs do not yield enough full five-minute windows for model scores.
- Recommendation: Run longer independent holdout faults with sustained traffic before interpreting F1/recall.

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`
- `backend/.ai/testing.md`
- `frontend/.ai/frontend-ai-rules.md`
