---
slug: incident-correlation-root-cause
title: Incident correlation and AI assisted root cause analysis
author: Yasin Serhat Peker
area: platform
status: active
verification: partial
created: 2026-11-26 15:34
updated: 2026-11-26 15:34
branches: main (local development copy; integration branch lacks the current detector implementation)
---

# Incident correlation and AI assisted root cause analysis

## Problem

Anomalies are currently separate detector records. Operators cannot see a shared incident, timeline, or evidence based root cause assessment. The collector only prints logs and traces, so they cannot be queried with an incident.

## Scope

**In:** deterministic scoped correlation, incident lifecycle and timeline, bounded technical log and request span storage, metric/deployment/trace evidence context, asynchronous optional external LLM analysis, incident API and UI; cross-service trace propagation and bounded search of retained local spans; transient provider retry.

**Out:** automatic remediation, ingestion of raw application log bodies, a general-purpose external tracing backend or search beyond retained local records, an LLM claim without available evidence.

**Existing behaviour preserved:** anomaly and detector APIs; fault evaluation; metric ingestion.

## Acceptance criteria

- [x] Related anomaly decisions share one incident, and a retry does not duplicate links or timeline entries. → `auto:backend tests`
- [x] Environment, service and time filters and superuser authorization govern incident reads and actions. → `auto:backend tests`
- [x] Open, investigating and resolved transitions are audited; resolved incidents do not absorb later anomalies. → `auto:backend tests`
- [x] Bounded log and request span records are authenticated, deduplicated, retained and included only as scoped evidence. → `auto:backend tests`
- [x] LLM context is bounded and redacted, output references existing evidence, and provider failure cannot change incident state. → `auto:backend tests`
- [x] Incident list, timeline, evidence and analysis are usable in the dashboard. → `auto:frontend build`
- [x] New provider explanations use clear Turkish while preserving evidence IDs and redacted aliases. → `auto:backend tests`
- [x] A workflow trace ID is propagated to dependent services, and an authorized, scoped lookup returns matching retained spans in timestamp order. → `auto:backend tests`
- [x] Temporary provider failures retry a bounded number of times and still end in a clear failed state if exhausted. → `auto:backend tests`

## Affected areas

| Area | Planned change |
|---|---|
| Backend | Models, correlation and evidence services, API, Celery, serializers, tests |
| Demo services | Technical request log/span publication |
| Frontend | Incident workspace and API types |
| Local runtime | Generated migrations in runtime volume; optional LLM environment variables |

## Open questions

None for the local implementation. Provider credentials and model are operator configuration and remain optional.
