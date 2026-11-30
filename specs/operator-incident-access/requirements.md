---
slug: operator-incident-access
title: Operator access and cross-service incident view
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-11-28 16:02
updated: 2026-11-28 16:38
branches: feature/operator-incident-access
---

# Operator access and cross-service incident view

## Problem

Only superusers can log in, while the end-user interface needs a restricted operator account. Incident lists require one service, hiding related incidents across the system.

## Scope

**In:** Explicit local operator role; restricted login and API access; explicit all-service incident list/detail scope; operator-facing incident filters and guidance; stale telemetry status; unresolved incident visibility independent of history range; task-first incident detail.

**Out:** Multi-tenant provisioning, production environments, model development UI, new telemetry storage, notification delivery and assignment storage.

**Existing behaviour preserved:** Superusers retain developer APIs. Fault and model mutations remain developer-only. Existing service-scoped incident requests remain valid.

## Acceptance criteria

- [x] Group member can log in and use read-only overview, service metrics and incident APIs; unaffiliated users cannot. → `auto:test`
- [x] Operator cannot call model, fault, ingestion or demo mutation APIs. → `auto:test`
- [x] Explicit `service=*` incident list returns deduplicated cross-service incidents within local environment and bounded time range. Missing scope remains invalid. → `auto:test`
- [x] Incident detail and status/analyze actions enforce role and requested scope. → `auto:test`
- [x] User interface defaults to all-service incidents, supports one-service filtering and explains the result. → `auto:build`
- [x] Existing frontend tests, backend access tests and diff checks pass. → `auto:test`
- [x] A service with only old aggregate windows is unknown, never healthy; recent anomaly evidence is not reused indefinitely. → `auto:test`
- [x] Unresolved incidents remain visible outside the history range and the overview count matches. → `auto:test`
- [x] Incident detail places service impact, evidence and next action before raw technical records. → `auto:build`
- [x] Detailed telemetry quality remains available to developers through the API but is absent from the operator screen and denied to operators. → `auto:test`
- [x] The primary incident action and completed AI recommendation appear before the timeline, with clear pending, failure and evidence states. → `auto:build`
- [x] The incident list has a compact initial view while retaining access to every returned incident. → `auto:build`
- [x] Navigation and page header omit repeated category and environment labels. → `auto:build`
- [x] A pending advisory result refreshes itself until complete or failed, with a clear long-wait message. → `auto:build`

## Affected areas

| Area | Planned change |
|---|---|
| Auth | Operator group membership and session role |
| API | Role permissions, explicit incident scope, freshness and unresolved visibility |
| Frontend | All-service incident navigation, filter and task-first detail |
| Tests/docs | Denial cases and role setup instructions |

## Open questions

None. The authorized local operator scope is all local services; future tenant scoping requires a separate design.
