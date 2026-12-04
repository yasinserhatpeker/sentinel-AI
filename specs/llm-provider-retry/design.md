---
slug: llm-provider-retry
title: Retry busy LLM providers from the task queue
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-04 18:39
updated: 2026-12-04 18:44
---

# Design — Retry busy LLM providers from the task queue

## Approach

1. `_post_provider` makes one request (timeout stays 12 s). On a transient failure it
   raises `TransientProviderError(code, retry_after)`. `code` is
   `analysis_provider_unavailable` or `analysis_provider_rate_limited`. `retry_after`
   holds the parsed `Retry-After` seconds, or `None`. It subclasses `ValueError`, so
   existing callers keep working.
2. `complete_analysis(analysis_id, final_attempt: bool)` checks the analysis is still
   `pending`, then calls the provider.
   - On a transient error that is not the final attempt, it writes the code to
     `failure_code`, keeps `status = pending`, and returns the suggested delay.
   - On a final attempt, or any other error, it marks the analysis `failed` as today.
3. `analyze_incident_root_cause` uses Celery `self.retry(countdown=…)` with
   `max_retries=3`.
   - The countdown is `retry_after` when it is between 1 s and 120 s. Otherwise it is
     the schedule value 30 s / 60 s / 120 s for retries 1 / 2 / 3, with up to 20% random
     spread.
   - `final_attempt` is `self.request.retries >= max_retries`.
   - The task never sleeps.
4. The API keeps the `incident-analysis.v1` shape. A `pending` analysis may now carry a
   non-null `failure_code`. That means "last attempt was transient; a retry is
   scheduled".
5. The frontend keeps polling while `status === "pending"`.
   - The normal interval stays 3 s. When `failure_code` is set it moves to 10 s.
   - The long-wait notice comes after 5 minutes instead of 90 s.
   - When `pending` has a transient `failure_code`, it shows the open-question-3 text.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: no new data. The existing
  `failure_code` field holds the last transient code while `pending`.
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: no endpoint, scope or permission change`
- Access mode and scope: unchanged.
- Denial behaviour: unchanged.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: the retry task updates only `IncidentAnalysis.failure_code`
  while `pending`, then `status`, `failure_code` and `completed_at` at the end, as today.
  Incident status is never touched.
- Audit and safe logging decision: no prompt, response or key is logged. A retry logs
  only the analysis ID, attempt number, code and countdown.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: `incident-analysis.v1` keeps the same shape.
  The meaning of `failure_code` while `pending` is documented here and in the frontend
  type.
- Redaction and external-egress decision: the same redacted context is sent. A single
  analysis can now cause up to 4 provider requests instead of up to 3 within seconds,
  spread over about 4 minutes.

### Operational safety

- Status: `confirmed`
- Retry/idempotency:
  - Retries are bounded (3) and only for transient codes.
  - Every run first checks `status == pending`, so a duplicate or late retry is a no-op.
  - One request per run keeps each run under the 30 s Celery limit.
- Rollback is reverting the commit.
- Schedule and cap approved 2026-12-04: 30 s / 60 s / 120 s with up to 20% spread; `Retry-After` used within 1–120 s.

## Probe findings

- `backend/demo/incident_analysis.py` `_post_provider` — 3 in-task attempts, sleeps 0.5 s and 1 s, 12 s timeout each.
- `backend/demo/tasks.py:85` — `analyze_incident_root_cause` has `autoretry_for=()` and `max_retries=0`.
- `backend/config/settings.py` — `CELERY_TASK_TIME_LIMIT = 30`, `CELERY_TASK_SOFT_TIME_LIMIT = 20`; one live failure took 28.9 s.
- `frontend/src/views/IncidentsView.vue:39` — polls every 3 s for 30 attempts (90 s), then sets `analysisWaitLong`.
- Live 2026-12-04: 13 of 18 requests got 503; requests after a pause of about 1 minute succeeded.

## Rejected alternatives

| Option | Why not |
|---|---|
| Longer sleeps inside the task | Blocks a worker for minutes and hits the 30 s Celery limit, leaving analyses stuck in `pending`. |
| New `retrying` status | Needs a model change and migration; `pending` + `failure_code` carries the same information. |
| Fallback model now | The key's model availability is unverified (`gemini-2.5-flash-lite` returned 404) and answer quality would vary; left for a later spec. |

## API and data contract

- Endpoint(s): unchanged.
- Event/schema fields: unchanged; `failure_code` may be non-null while `status` is `pending`.
- Query parameters and response shape: unchanged.
- Compatibility: older clients show `pending` as before; they only miss the retry message.

## Impact analysis

- Changed: provider call loop, analysis task, incident screen polling and message.
- Possibly affected: `IncidentWorkspace.vue` also changed on `feature/dashboard-redesign`; expect a small merge conflict there.
- Risk: low to medium; retries are bounded and idempotent.
- Recommendation: merge after `fix/llm-evidence-limits`.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Retry transient provider failures by re-queuing the Celery task, not by sleeping in it | Spikes last minutes; in-task sleeps block workers and can exceed the task time limit. |
| 2026-12-04 | Approve schedule 30/60/120 s (±20%), `Retry-After` cap 120 s and the operator message | User approval of the open questions. |

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `specs/incident-correlation-root-cause/design.md`
- `specs/llm-evidence-limits/design.md`
