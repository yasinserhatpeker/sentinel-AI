---
slug: llm-provider-retry
title: Retry busy LLM providers from the task queue
author: Yasin Serhat Peker
area: backend
status: done
created: 2026-12-04 18:39
updated: 2026-12-05 10:09
---

# Tasks — Retry busy LLM providers from the task queue

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines: `demo.tests` 159 tests OK on `fix/llm-evidence-limits`, 2026-12-04; frontend 36 tests OK on `feature/dashboard-redesign`.

## Phase 1 — Implement

- [x] Single-attempt `_post_provider` raising `TransientProviderError` with `Retry-After`.
- [x] `complete_analysis` distinguishes scheduled retry from final failure.
- [x] `analyze_incident_root_cause` re-queues with the agreed schedule and cap.
- [x] Backend tests for retry, cap, final failure, non-transient failure and idempotency.
- [x] Frontend: keep polling while retrying; show the provider-busy message; update the type comment.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Transient failure re-queues | `auto:test` | `test_busy_provider_requeues_and_keeps_analysis_pending_until_last_attempt` OK, 2026-12-04 |
| `Retry-After` honoured and capped | `auto:test` | `test_provider_retry_after_is_capped_and_permanent_rejection_is_not_transient`, `test_retry_countdown_follows_schedule_with_bounded_spread` OK, 2026-12-04 |
| Final failure after last retry | `auto:test` | `test_busy_provider_requeues_and_keeps_analysis_pending_until_last_attempt` (retries=3 → `failed`, no re-queue) OK, 2026-12-04 |
| Non-transient fails at once | `auto:test` | `test_non_transient_failure_fails_at_once_and_late_retry_is_a_no_op` OK, 2026-12-04 |
| Late retry is a no-op | `auto:test` | same test: provider not called once the analysis is `failed`; OK, 2026-12-04 |
| One request per run | `auto:test` | `test_provider_makes_one_request_and_marks_transient_failures` (`urlopen.call_count == 1`) OK, 2026-12-04 |
| Backend suite passes | `auto:test` | `docker compose run --rm api python manage.py test demo.tests`: Ran 163 tests, OK, 2026-12-04 |
| Frontend tests and build pass | `auto:test` | `npx vitest run`: 26 tests passed; `npm run build` OK, 2026-12-04 |
| Live busy provider shows retry message | `manual:ui` | pending. 2026-12-04 live run on a real local analysis: first request answered in 5.6 s → `complete`, `failure_code` empty; the provider was not busy, so the retry path was not observed live. The UI message needs this branch merged with the incident screen. |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: llm-provider-retry`.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. The delivered work is merged and later specs built on it. These items were not pursued further.

Open when closed:

- With the live provider busy, an analysis shows the retrying message and later completes or fails with the final code → `manual:ui`
