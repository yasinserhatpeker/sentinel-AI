---
slug: llm-evidence-limits
title: State LLM output limits to the provider
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-04 18:21
updated: 2026-12-04 18:52
branches: fix/llm-evidence-limits → main
---

# State LLM output limits to the provider

## Problem

`validate_llm_result` accepts at most 10 evidence IDs, 5 alternative hypotheses, 5 next
steps, 240 characters per list item and 500 characters for the probable cause. The
instructions sent to the provider never state these limits.

A live check on 2026-12-04 against `gemini-3.1-flash-lite` on a local incident with 33
evidence tokens: of 5 answered requests, 4 failed with `analysis_evidence_invalid`. Each
failed answer cited 11 evidence IDs, and every one of those IDs was real. The model was
not inventing evidence; it was over the unstated limit. As a result most incident
analyses fail for a reason the provider could not know about.

## Scope

**In:** State the validator's limits in the provider instructions. Send a Gemini
`responseSchema` with the same limits. Keep both in one set of constants shared with the
validator.

**Out:** Raising or lowering the limits. Silently truncating provider output. Handling
Gemini `503 UNAVAILABLE` ("high demand") beyond the existing three retries. Frontend
changes.

**Existing behaviour preserved:** The validator still fails closed: an over-limit or
invented evidence ID still raises `analysis_evidence_invalid`. The context sent to the
provider is unchanged (same redacted, aliased, bounded evidence). The analysis stays
advisory and operator initiated.

## Acceptance criteria

- [x] Provider instructions state every validator limit, read from the same constants the validator uses → `auto:test`
- [x] The Gemini request carries a `responseSchema` with `maxItems` 10 for `evidence_ids` and 5 for both lists → `auto:test`
- [x] A provider answer with 11 valid evidence IDs is still rejected with `analysis_evidence_invalid` → `auto:test`
- [x] `docker compose run --rm api python manage.py test demo.tests.test_incidents` passes → `auto:test`
- [x] On a local incident with more than 10 evidence tokens, 5 answered live Gemini requests all pass validation; provider `503` answers are excluded and counted separately → `manual:api`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/incident_analysis.py` | Shared limit constants; limits in instructions; Gemini `responseSchema` |
| `backend/demo/tests/test_incidents.py` | Tests for instructions, schema and the 11-ID rejection |

## Open questions

None.
