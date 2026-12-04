---
slug: llm-provider-retry
title: Retry busy LLM providers from the task queue
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-04 18:39
updated: 2026-12-04 18:44
branches: fix/llm-provider-retry → main (after fix/llm-evidence-limits)
---

# Retry busy LLM providers from the task queue

## Problem

On 2026-12-04 `gemini-3.1-flash-lite` answered 13 of 18 live requests with
`503 UNAVAILABLE` ("high demand"). Such spikes last minutes; requests sent about a
minute later succeeded.

Today `_post_provider` retries inside the Celery task with 0.5 s and 1 s pauses, then
marks the analysis `failed` with `analysis_provider_unavailable`. The task itself has
`max_retries=0`. So a busy provider fails an analysis within seconds.

These in-task retries also risk a stuck analysis. Three 12 s request timeouts plus
pauses can exceed `CELERY_TASK_TIME_LIMIT = 30` s (one live failure took 28.9 s). If the
worker kills the task, the analysis stays `pending` forever.

## Scope

**In:**
- Transient provider failures are retried by re-queuing the Celery task with growing
  delays, instead of sleeping inside the task.
- Transient means HTTP 408, 429, 500, 502, 503, 504, a network error or a timeout.
- A `Retry-After` header is honoured within a cap.
- Each task run stays well under the Celery time limit.
- While a retry is scheduled, the analysis stays `pending` and the API says why.
- The incident screen keeps polling and shows a "provider busy, retrying" message.

**Out:**
- A fallback model.
- Retrying non-transient failures: rejected request, invalid output, invalid evidence,
  incomplete answer, provider not configured.
- Recovering analyses already stuck in `pending`.
- Redesigning the incident screen; that stays in `dashboard-redesign`.

**Existing behaviour preserved:**
- Validation and failure codes are unchanged.
- Provider failures never change incident status.
- The analysis stays advisory and operator initiated.
- The request context is unchanged.

## Acceptance criteria

- [x] A transient provider failure re-queues the task with the scheduled delay and leaves the analysis `pending` with the transient code in `failure_code` → `auto:test`
- [x] A `Retry-After` value is used when present and capped → `auto:test`
- [x] After the last scheduled retry the analysis becomes `failed` with the transient code → `auto:test`
- [x] Non-transient failures fail at once with no re-queue → `auto:test`
- [x] A retried task that finds the analysis no longer `pending` does nothing → `auto:test`
- [x] One task run makes at most one provider request, bounded by the request timeout → `auto:test`
- [x] `docker compose run --rm api python manage.py test demo.tests` passes → `auto:test`
- [x] Frontend unit tests and build pass → `auto:test`
- [ ] With the live provider busy, an analysis shows the retrying message and later completes or fails with the final code → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/incident_analysis.py` | Single-attempt provider request; typed transient error carrying `Retry-After`; `complete_analysis` reports retry vs final |
| `backend/demo/tasks.py` | `analyze_incident_root_cause` re-queues with the retry schedule |
| `backend/demo/tests/test_incidents.py` | Retry, cap, final failure, non-transient and idempotency tests |
| `frontend/src/views/IncidentsView.vue`, `frontend/src/components/IncidentWorkspace.vue`, `frontend/src/analysis/types.ts` | Poll while retrying; "provider busy" message |

## Open questions

None. Resolved 2026-12-04 by Yasin Serhat Peker:

1. Retry schedule: re-queue after 30 s, 60 s and 120 s with up to 20% random spread.
2. `Retry-After` is used when it is between 1 s and 120 s; otherwise the schedule applies.
3. Operator message while retrying: "Sağlayıcı şu an yoğun. Sentinel birazdan yeniden deneyecek."
