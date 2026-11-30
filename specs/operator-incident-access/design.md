---
slug: operator-incident-access
title: Operator access and cross-service incident view
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-11-28 16:02
updated: 2026-11-28 16:38
---

# Design — Operator access and cross-service incident view

## Approach

Use a Django `sentinel-operator` group as an explicit local dashboard role. Superusers remain developers. Return `role` in the existing auth session payload. Use a read permission for dashboard data, and a separate operator permission for incident status/AI request. Developer-only write endpoints remain superuser-only. Use `service=*` only for incident APIs; require the parameter so omission never widens a query. Treat aggregate windows older than 15 minutes as unknown; keep unresolved incidents visible independently of the history range. Put incident summary and next action before technical evidence.

## Blocking decisions

### Data ownership and retention

- Status: confirmed
- Scope, source and retention/deletion behaviour: existing local incident and telemetry data; no new stored data or retention changes.
- Migration required: no. Django's existing Group table stores membership.

### Authentication and query visibility

- Status: confirmed
- Access mode and scope: active superuser or active member of `sentinel-operator`; local environment only. Operators may see all local services through an explicit `service=*` incident scope. Telemetry quality and model evaluation APIs are developer-only.
- Denial behaviour: 401 without authentication, 403 without role, 400 for missing/invalid scope, 404 for an incident outside requested scope.

### Mutation, audit and logging

- Status: confirmed
- State-changing paths: operators may transition incident status and request advisory analysis; these already record actor/requester. Model, fault, demo and telemetry write paths remain developer or machine-only.
- Audit and safe logging decision: retain existing incident timeline and analysis requester, no new raw payload logging.

### Telemetry contract and privacy

- Status: confirmed
- Schema/version and cardinality controls: retain existing response schemas and bounded list limits. Add `role` to auth session payload; `service=*` is query syntax, not a stored service.
- Redaction and external-egress decision: existing bounded incident context and LLM controls remain unchanged.

### Operational safety

- Status: confirmed
- Retry/idempotency, fault-injection controls and rollback: fault APIs stay superuser-only. Permission and scope changes can be reverted without data migration.

## Probe findings

- `backend/demo/auth_views.py` restricts login/refresh to superusers.
- `backend/demo/views.py` protects incident APIs with `IsSuperUser`, but some telemetry and demo write views use the default authenticated permission.
- `backend/demo/serializers.py` requires a concrete service for incident queries.
- `frontend/src/App.vue` uses the selected service for all incident requests.

## Rejected alternatives

| Option | Why not |
|---|---|
| Hide developer buttons only | API access would remain too broad or operator login impossible. |
| Omit service to mean all | Silently widens queries and violates explicit scope. |
| Use `is_staff` as operator | Conflates dashboard use with Django administration. |

## API and data contract

- Auth login/refresh user object adds `role: "developer" | "operator"`.
- Incident list and detail/action endpoints accept `service=*` for explicit cross-service local scope. Concrete service remains supported.
- The `overview.v3.open_incidents` nullable field now reports all unresolved local incidents; its type remains nullable for older producers. `overview.v3` adds `unknown_service_count` and the service status `unknown` for stale aggregates.
- The incident list applies the history range to resolved incidents; unresolved incidents started before the range remain visible if their `started_at` precedes the requested end.
- List response remains `incidents.v1`; existing list limit and 30-day bound remain.
- No new model or migration. Detailed telemetry quality stays in the developer API and is removed from the operator screen.

## Impact analysis

- Changed: local authentication, dashboard API permissions, incident scope and frontend filtering.
- Possibly affected: existing tests expecting ordinary users to be denied; ungrouped ordinary users remain denied.
- Risk: accidental operator access to developer writes; regression tests cover each write family.
- Recommendation: create operator users by explicit group assignment, never auto-assign during login.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-11-28 | `sentinel-operator` group and `service=*` | Explicit role and query scope meet the requested user experience. |
| 2026-11-28 | Unknown on stale telemetry and persistent open incidents | Operator views must not imply health or conceal work when data is old. |

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`
- `backend/.ai/queryset-authorization.md`
- `frontend/.ai/frontend-ai-rules.md`
