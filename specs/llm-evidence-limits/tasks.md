---
slug: llm-evidence-limits
title: State LLM output limits to the provider
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-04 18:21
updated: 2026-12-04 18:52
---

# Tasks — State LLM output limits to the provider

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines: `demo.tests.test_incidents` 21 tests OK on 2026-12-04 (fresh `api` container); live Gemini 1 of 5 answered requests passed validation.

## Phase 1 — Implement

- [x] Add shared limit constants and use them in `validate_llm_result`.
- [x] State the limits in the provider instructions.
- [x] Add the Gemini `responseSchema`.
- [x] Add tests for instructions, schema and 11-ID rejection.
- [x] Pin `INCIDENT_LLM_PROVIDER=openai` in `test_provider_response_rejects_fabricated_evidence`; it inherited `gemini` from the worker container environment and failed there.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Limits in instructions | `auto:test` | `test_provider_is_told_the_output_limits_and_over_limit_evidence_fails_closed` OK, 2026-12-04 |
| Gemini response schema | `auto:test` | same test asserts `minItems` 1 / `maxItems` 10 and 5; OK, 2026-12-04 |
| 11 IDs still rejected | `auto:test` | same test raises `analysis_evidence_invalid` for 11 valid IDs; OK, 2026-12-04 |
| Incident suite passes | `auto:test` | `docker compose run --rm api python manage.py test demo.tests.test_incidents`: Ran 22 tests, OK; full `demo.tests`: Ran 159 tests, OK, 2026-12-04 |
| 5 live answers validate | `manual:api` | 2026-12-04, `gemini-3.1-flash-lite`, local incident with 33 evidence tokens: 5 of 5 answered requests passed validation (3–4 evidence IDs each); 13 provider `503 UNAVAILABLE` answers excluded. Schema accepted, no HTTP 400. Results not stored. |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: llm-evidence-limits`.
