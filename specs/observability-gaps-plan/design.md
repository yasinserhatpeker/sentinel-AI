---
slug: observability-gaps-plan
title: Closing the gaps an observability buyer asks about, starting with alert rules and paging
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-12 12:05
updated: 2026-12-12 12:40
---

# Design — Closing the gaps an observability buyer asks about, starting with alert rules and paging

## Approach

**Rules.** An `AlertRule` names a metric already aggregated per minute (latency p95, error rate,
request count, queue depth, failed jobs, CPU, memory), a service or `*`, `above|below`, a threshold
and a duration in minutes (1–60). The per-minute pipeline evaluates enabled rules after
aggregation. A rule that holds for its duration creates a decision of type `rule` that the existing
correlation attaches to an incident, so incidents, notifications, audit and traceability stay one
flow. The decision stores rule id and version for traceability.

**Maintenance windows.** Checked in notification dispatch, not in detection, so incidents are
still recorded and the timeline shows "silenced by maintenance window".

**Channels.** `NotificationChannel.Kind` gains `email` and `webhook`. Webhooks send
`incident-webhook.v1` JSON with an `X-Sentinel-Signature` HMAC-SHA256 header; the secret is shown
once and stored hashed or encrypted. Delivery uses the existing dispatch task with bounded retries.

## Blocking decisions

### Data ownership and retention

- Status: `pending`
- Scope, source and retention/deletion behaviour: rules, windows and channels belong to a
  workspace and are deleted with it; delivery attempts kept as long as notifications are.
- Migration required: yes (new models and channel kinds); generated per environment, never committed.

### Authentication and query visibility

- Status: `pending`
- Access mode and scope: owner/admin manage; operators and viewers read rules and windows.
- Denial behaviour: 403 with the existing error shape; another workspace's objects return 404.

### Mutation, audit and logging

- Status: `pending`
- State-changing paths: rule, window and channel create/update/delete; channel test.
- Audit and safe logging decision: every change audited with allow-listed summary keys; webhook
  URLs logged by host only, secrets never.

### Telemetry contract and privacy

- Status: `pending`
- Schema/version and cardinality controls: rule count capped; rule evaluation reads existing
  aggregates only.
- Redaction and external-egress decision: webhook and e-mail payloads carry incident title,
  severity, services, times and a link; no raw telemetry. Egress only to URLs a workspace admin set.

### Operational safety

- Status: `pending`
- Retry/idempotency, fault-injection controls and rollback: idempotent delivery keyed by incident
  event; retries with backoff and a cap; rules can be disabled individually; fault injection unchanged.

## Probe findings

- `backend/sentinel/models/notifications.py:18` — `NotificationChannel` with a `kind` choice.
- `backend/sentinel/notifications/dispatch.py` — existing delivery path to extend.
- `backend/sentinel/incidents/correlation.py` — decisions attach to incidents; reuse for rule decisions.
