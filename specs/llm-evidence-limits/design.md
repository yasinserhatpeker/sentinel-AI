---
slug: llm-evidence-limits
title: State LLM output limits to the provider
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-04 18:21
updated: 2026-12-04 18:52
---

# Design — State LLM output limits to the provider

## Approach

1. Add module constants in `incident_analysis.py`: `LLM_MAX_EVIDENCE = 10`,
   `LLM_MAX_LIST_ITEMS = 5`, `LLM_MAX_ITEM_CHARS = 240`, `LLM_MAX_SUMMARY_CHARS = 500`.
   `validate_llm_result` reads them instead of literals. The values do not change.
2. Extend the shared instructions with one sentence built from the constants. Example:
   "Cite 1 to 10 of the most relevant evidence IDs; give at most 5 alternative
   hypotheses and at most 5 next steps, each under 240 characters; keep
   probable_root_cause under 500 characters." Both providers receive it.
3. For Gemini only, add `generationConfig.responseSchema`. It is an `OBJECT` with the
   five required keys. `evidence_ids` is an array of strings with `minItems` 1 and
   `maxItems` 10. Both lists are string arrays with `maxItems` 5. `confidence` is a
   `NUMBER` from 0 to 1. This lets the provider enforce the limits during generation
   instead of only being told about them.
4. The validator is unchanged in behaviour, so output that still breaks a limit fails
   closed.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no model, field or retention change`
- Scope, source and retention/deletion behaviour: unchanged.
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: no endpoint or query change`
- Access mode and scope: unchanged.
- Denial behaviour: unchanged.

### Mutation, audit and logging

- Status: `not_applicable: same IncidentAnalysis fields and failure codes`
- State-changing paths: unchanged.
- Audit and safe logging decision: unchanged; no prompt or response is logged.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: stored `result` shape and limits unchanged.
- Redaction and external-egress decision: the provider still receives only the existing
  aliased, redacted context. The additions are static instruction text and a static
  response schema; no new data leaves the system.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: retry policy unchanged.
  Rollback is reverting the commit. Verified live on 2026-12-04:
  `gemini-3.1-flash-lite` accepts `responseSchema` with `minItems`/`maxItems`.

## Probe findings

- `backend/demo/incident_analysis.py:172` — `len(references) > 10` raises `analysis_evidence_invalid`.
- `backend/demo/incident_analysis.py:274` — instructions name the keys but no limits.
- Live 2026-12-04: model cited `e1, e3 … e21` (11 valid tokens) four times in a row.

## Rejected alternatives

| Option | Why not |
|---|---|
| Truncate to the first 10 IDs | Code, not the model, would pick which evidence disappears; the cited set could stop supporting the stated cause. |
| Raise the limit | The context bound and UI were designed around 10 citations; the defect is that the provider was never told. |
| Retry on `analysis_evidence_invalid` | Same prompt gives the same answer; it only adds cost and latency. |

## API and data contract

- Endpoint(s): unchanged.
- Event/schema fields: unchanged; `IncidentAnalysis.result` keeps the same keys and limits.
- Query parameters and response shape: unchanged.
- Compatibility: fully compatible; stored analyses are unaffected.

## Impact analysis

- Changed: provider request body (instruction text; Gemini `responseSchema`).
- Possibly affected: OpenAI path receives the longer instruction only.
- Risk: low; validator still guards output.
- Recommendation: ship as a fix to `main`.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Tell the provider the limits and enforce them with a Gemini response schema instead of truncating | Keeps evidence selection with the model and keeps the validator fail-closed. |

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `specs/incident-correlation-root-cause/design.md`
