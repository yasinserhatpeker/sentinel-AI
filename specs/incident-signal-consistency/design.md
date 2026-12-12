---
slug: incident-signal-consistency
title: One status across screens and incident evidence that matches its finding
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-12 11:58
updated: 2026-12-12 12:40
---

# Design — One status across screens and incident evidence that matches its finding

## Approach

**One status rule.** `views/overview.py` marks a service `degraded` only when a deviation
decision is newer than 15 minutes. An incident resolves after three quiet five-minute windows
(`QUIET_WINDOWS_TO_RESOLVE` in `incidents/correlation.py`), so there is a gap where the service
is "healthy" but its incident is open. A shared helper returns, per service, `degraded`
(fresh deviation or fault), `recovering` (open/investigating incident, no fresh deviation),
`healthy` or `unknown`. Overview, service detail and incident list use it. `overview.v4` adds
`recovering_service_count`; v3 fields stay for one release.

**Evidence from the stored analysis.** `incidents/analysis.py::metric_deviations` already stores
value, normal, change and score for each feature field of the incident. The frontend instead
rebuilds "normal" from telemetry series for five fields only (`BASELINE_SOURCES` in
`frontend/src/incidents/sentinel-finding.ts`), which is why most rows show "—" and why its numbers
can differ from the finding. The detail payload will carry the stored deviations and
`lead_metric` (highest score in the unhealthy direction); the table and chart read only these.
`IncidentMetricPanel` currently picks the first metric that has data (latency first); it will
open on `lead_metric` and offer the other evidence metrics as tabs.

**Direction.** Each feature field gets an unhealthy direction (latency, errors, failed jobs,
queue: up; request count: either). Rows that moved only in the healthy direction move to a
"Changed but healthy" line or are hidden.

**Title and severity reason.** Titles are built today in several frontend places. One backend
helper builds `title` (no new column) and every payload carries it; list, detail, notifications
and history read it. `severity_reason` is built from the lead deviation with the
same plain-language rules the finding uses.

**Suggestions.** The prompt receives only the evidence rows and related services, and is told
which data does not exist. Output steps that mention logs, traces or unknown services are dropped
before storage; if none remain, no suggestion is shown and the panel says why.

## Blocking decisions

### Data ownership and retention

- Status: `pending`
- Scope, source and retention/deletion behaviour: derived fields only, from data already stored
  with the incident; retention unchanged.
- Migration required: no if `severity_reason` and `title` are computed when the payload is built
  (proposal); yes if they are stored. Migrations are generated per environment, never committed.

### Authentication and query visibility

- Status: `pending`
- Access mode and scope: unchanged workspace and environment scope on every query.
- Denial behaviour: unchanged.

### Mutation, audit and logging

- Status: `not_applicable: read-side and wording changes; no new state-changing path`

### Telemetry contract and privacy

- Status: `pending`
- Schema/version and cardinality controls: `overview.v4`; incident detail schema bump.
- Redaction and external-egress decision: the suggestion prompt gets fewer fields than today;
  redaction rules unchanged.

### Operational safety

- Status: `not_applicable: no fault injection, retries or background job changes`

## Probe findings

- `backend/sentinel/views/overview.py:58` — 15-minute freshness window for `degraded`.
- `backend/sentinel/incidents/correlation.py:42` — `QUIET_WINDOWS_TO_RESOLVE = 3`.
- `backend/sentinel/incidents/analysis.py:106` — stored deviations with normal values.
- `frontend/src/components/dashboard/IncidentMetricPanel.vue:37` — chart candidates, latency first.
- `frontend/src/incidents/sentinel-finding.ts:130` — `BASELINE_SOURCES`, five fields only.
