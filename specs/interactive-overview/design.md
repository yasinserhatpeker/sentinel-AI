---
slug: interactive-overview
title: An overview that narrows as you select and compares a chosen range with normal
author: Yasin Serhat Peker
area: frontend
status: draft
created: 2026-12-12 15:05
updated: 2026-12-12 15:05
---

# Design — An overview that narrows as you select and compares a chosen range with normal

## Approach

**One selection state, kept in the address.** `OverviewView.vue` already writes `aralik` and
`olcum` with `router.replace`. A small composable owns `servis`, `baslangic` and `bitis` the same
way, validates them (known service, ISO times inside the shown period) and drops invalid values
instead of failing. Figures, chart and table read the selected service from it.

**Brush on the existing chart.** `ServiceLinesChart.vue` already tracks the pointer for its
readout. A drag (pointer down, move, up) emits a range in chart time. The shaded band and the
words under the chart are both drawn from the same emitted values. Two time inputs below the
chart set the same range for keyboard and screen reader users.

**Comparison endpoint.** `GET /api/telemetry/v1/compare/` with `environment`, `service` (or `*`),
`start` and `end`. For each service, the `TelemetryFeature` windows in the range are reduced to one
value per field (median), then compared with the service's normal windows through the same
`metric_deviations` rules incident evidence uses. That keeps one definition of "normal" and
"harmful change" in the product. The response is `range-compare.v1`: per service, `rows` (metric,
value, normal, change, score) and `unmeasured` (fields without enough history), plus
`incident_ids` of incidents that overlap the range.

**Panel.** A side panel on wide screens and a section under the chart on narrow ones. Rows reuse
the evidence-row formatting from `incidents/sentinel-finding.ts`, so values and changes read the
same as on the incident page.

## Blocking decisions

### Data ownership and retention

- Status: `pending`
- Scope, source and retention/deletion behaviour: read-only, from stored features and incidents.
  A range outside the retention period returns empty rows with a reason. No new storage.
- Migration required: no.

### Authentication and query visibility

- Status: `pending`
- Access mode and scope: `WorkspaceScopedView`; workspace, environment and service scope on
  every query, like the series endpoint.
- Denial behaviour: unknown service or out-of-scope environment returns the same error as the
  series endpoint.

### Mutation, audit and logging

- Status: `not_applicable: read-only endpoint and client-side state`

### Telemetry contract and privacy

- Status: `pending`
- Schema/version and cardinality controls: `range-compare.v1`; at most 24 hours and the
  workspace's services; rows per service capped like incident evidence.
- Redaction and external-egress decision: no external calls; aggregate values only.

### Operational safety

- Status: `pending`
- The endpoint reads at most 1440 feature windows per service. Query cost is checked against
  the demo data before activation.

## Probe findings

- `frontend/src/views/OverviewView.vue:95` — range and metric already kept in the address.
- `frontend/src/components/dashboard/ServiceLinesChart.vue:78` — pointer tracking exists for the
  readout; legend buttons pin a line.
- `backend/sentinel/incidents/analysis.py:106` — `metric_deviations(feature, baseline)` holds the
  normal and harmful-direction rules.
- `backend/sentinel/incidents/analysis.py:144` — normal windows are the 24 hours before the start,
  excluding flagged windows, at least 12 and at most 288.
