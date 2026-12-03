---
slug: incident-correlation-root-cause
title: Incident correlation and AI assisted root cause analysis
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-11-26 15:34
updated: 2026-11-26 15:34
---

# Tasks — Incident correlation and AI assisted root cause analysis

## Phase 0 — Probe and gates
- [x] Read project rules, anomaly path, telemetry and dependency flow.
- [x] Record blocking decisions in `design.md`.
- [x] Record current baseline: no incident/log/span model or query endpoint; collector debug export only.

## Phase 1 — Implement
- [x] Add incident, membership, timeline, analysis and bounded technical evidence models.
- [x] Add deterministic retry safe correlation and status lifecycle.
- [x] Add authenticated evidence ingest and scoped incident API.
- [x] Add bounded context and optional asynchronous LLM provider.
- [x] Add dashboard incident view and technical publisher.
- [x] Render validated LLM evidence references as readable links to the corresponding incident decision, log/span or deployment record; frontend TypeScript and production build passed on 27 November 2026.
- [x] Document local runtime migration and provider configuration.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Backend behaviour | `auto:test` | 2026-11-26: 88 tests passed against PostgreSQL in a disposable Docker test database. Runtime migration succeeded. Live bounded backfill linked 44 decisions into 11 incidents; one demo request produced one log and one span. Authorized incident list and detail returned 200. |
| Frontend contract | `auto:build` | 2026-11-26: vue-tsc and Vite build passed (35 modules); live frontend returned HTTP 200. Visual interaction remains unchecked. |
| Docker storage | `auto:runtime` | 2026-11-26: Recreated project containers without deleting named volumes, recovering about 30 GB of Docker VM space. Bounded each service's JSON logs to three 10 MB files. All core services started healthy. |
| Gemini provider | `auto:llm-e2e` | 2026-11-26: Synthetic live API call returned a valid response; operator-authorized existing incident analysis completed via Celery, saved three valid evidence references, and restored service aliases locally. The tested incident had no log or trace evidence. |

- [x] Record every automatic command result.
- [ ] Confirm any future commit trailer uses `Spec: incident-correlation-root-cause`.
