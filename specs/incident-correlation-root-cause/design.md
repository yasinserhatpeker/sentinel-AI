---
slug: incident-correlation-root-cause
title: Incident correlation and AI assisted root cause analysis
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-11-26 15:34
updated: 2026-11-26 15:34
---

# Design — Incident correlation and AI assisted root cause analysis

## Approach

Each completed feature window is scored before correlation. One preferred anomaly decision per feature is selected (active Isolation Forest, then static threshold, then Median/MAD). A candidate joins an open incident in the same environment when it occurs within 15 minutes of the latest linked anomaly and its service matches or is one dependency hop from a member service. Membership records the rule and detector identity. New incidents begin `open`; operator transitions to `investigating` and `resolved` append timeline events. A resolved incident never reopens implicitly.

The context builder collects bounded feature metrics and technical log/span records around member windows, plus deployment and trace references. Missing sources are marked unavailable. A user requested Celery task calls the external Responses API only when configured; its structured result is validated against existing evidence IDs and stored as advisory analysis.

## Blocking decisions

### Data ownership and retention
- Status: `confirmed`
- Scope, source and retention/deletion behaviour: SentinelAI owns incident and analysis records. Technical logs/spans use the existing raw telemetry retention period; incident summaries and decision links follow local derived-data lifecycle. Raw records are purged by the existing cleanup task.
- Migration required: yes, generated in the local Docker migration volume.

### Authentication and query visibility
- Status: `confirmed`
- Access mode and scope: JWT superuser for incident reads/actions; existing signed machine principal or superuser JWT for technical ingest. Query requires explicit local environment, service and bounded time range.
- Denial behaviour: unauthorized 401/403; mismatched incident scope 404.

### Mutation, audit and logging
- Status: `confirmed`
- State-changing paths: correlation task, status transition and requested analysis task. Timeline records actor, transition and evidence IDs. No raw payload or provider key enters logs.

### Telemetry contract and privacy
- Status: `confirmed`
- Schema/version and cardinality controls: `technical-evidence.v1`, maximum batch size and strict allowlisted fields. Request outcome and duration only; no URL, message, user, stack or request body. Evidence context is capped by count and byte size.
- Redaction and external-egress decision: only numeric metrics, bounded technical codes and random IDs may enter the optional LLM request. No raw logs or arbitrary dimension values are sent.

### Operational safety
- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: unique event and decision membership keys, transactional correlation, background analysis with bounded timeout, explicit status transitions. Disable the scheduled task and analysis action to stop new work; no automatic remediation.

## API and data contract

- `POST /api/technical-evidence/v1/`: authenticated bounded log and span batch.
- `GET /api/incidents/v1/`: `environment`, `service`, `start`, `end`, `limit`.
- `GET /api/incidents/v1/<id>/`: same environment and service scope; timeline, evidence and latest analysis.
- `POST /api/incidents/v1/<id>/status/`: explicit environment, service and next status.
- `POST /api/incidents/v1/<id>/analyze/`: queues advisory analysis; returns `202`.
- All responses carry a `.v1` schema marker. No LLM result controls a status transition.

## Probe findings

- `backend/demo/detection/service.py`: decisions already persisted per feature and detector.
- `backend/demo/models.py`: metric events carry deployment and trace IDs; no log/span store.
- `telemetry/collector-config.yaml`: logs and traces currently use debug exporter only.
- `demo-services/common/middleware.py`: real request measurements and a generated trace ID are available at publication time.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-11-26 | Add bounded technical log/span store alongside current metric path | Makes evidence queryable without persisting sensitive raw application logs. |
| 2026-11-26 | Keep the LLM advisory and operator initiated | Prevents unreviewed automated conclusions or status changes. |
| 2026-11-27 | Link returned LLM evidence IDs to the matching visible incident records. | Operators should be able to inspect the cited metric decision, log, span or deployment evidence without interpreting opaque IDs. This is a frontend-only presentation change to the existing v1 context contract. |
| 2026-11-29 | Propagate a random workflow trace ID through Compose-internal HTTP calls and expose a bounded `traces.v1` read over retained technical spans. | Existing evidence retention and explicit local scope remain authoritative; no raw body or URL is stored. This provides cross-service search for the local demo workflow, not a general-purpose tracing backend. |
| 2026-11-29 | Retry only transient provider transport, rate-limit and server failures with a small bounded delay. | Keep malformed output, invalid credentials and unsupported configuration visible as terminal failures; do not duplicate incident state changes. |

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `docs/research/observability-incident-management.md`
