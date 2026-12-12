---
slug: incident-page-evidence
title: Incident page evidence - what changed before, what is different, what happened
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-12 16:28
updated: 2026-12-12 16:45
branches: core-development
---

# Incident page evidence - what changed before, what is different, what happened

## Problem

The incident page says where an incident started and what to check first, but the
evidence behind that sentence is thinner than the evidence competitors show. The competitor
report of 12 Dec 2026 ("SentinelAI rakip analizi ve panel ilhamları", package 1) names
four gaps:

- **Releases are hidden.** Releases of member services and their dependencies are already
  stored and attached to the incident context (`context.deployments`), and the first step
  names the latest release. But on the page they only appear inside the closed "Decision
  record", and the deviation chart does not show when a release went out. Sentry and
  PagerDuty put this next to the chart.
- **No "what is different?".** Grafana's comparison tab and Honeycomb BubbleUp compare the
  slow period with normal and rank what makes the difference. We show sampled log and span
  records, but not which release, error code or member service the bad records come from
  more often than usual.
- **No similar past incidents.** PagerDuty, incident.io and Sentry show earlier incidents of
  the same kind and how they ended. We show nothing, though every incident is kept.
- **The timeline reads like a log.** The timeline sits in the closed decision record as
  technical entries. Sentry's activity feed shows the same facts as plain sentences
  ("became ongoing after 7 days").

## Scope

**In:**

- Releases near the incident shown in the "Deviation" section as one plain sentence per
  release, and as a thin vertical line on the deviation chart at each release time.
- A "What is different" block in the "Deviation" section. It compares log and span records
  in the incident window with the same services' records in a normal window before it.
  It ranks release (`deployment_id`), error code (`event_code`) and member service by how
  much more often they appear among slow or failing records than usual. Each row is one
  sentence, for example "72 % of the failing requests come from release 2.4.1, normally 0 %".
- A "Similar past incidents" block in the "Incident" section: up to three earlier incidents
  in the same environment with the same root service and lead metric, each with its date,
  how long it lasted and how it ended.
- The timeline moved out of the closed decision record into a visible "What happened"
  list, in plain sentences, in Turkish and English. The decision record keeps the
  measurements and related records.

**Out:**

- Comparison by endpoint (route). Log and span evidence is allowlisted and has no route
  field. Adding one is a telemetry contract and privacy change and gets its own spec
  (resolved question 1).
- Selecting a range on the chart to compare it. That is the interactive-overview spec.
  This spec always compares the whole incident window.
- Sending the comparison or the similar incidents to the external LLM. The analysis
  context stays as it is (`root-cause-context.v1`).
- Deploy markers on the overview and service charts. They stay in observability-gaps-plan
  item 3, which can reuse the marker added here.
- Storing anything new. The blocks read only data that is already kept.

**Existing behaviour preserved:** the finding, its first step (including the release step
from the root cause engine), detection, correlation, auto-resolve, the analysis context
and its version, the decision record's measurements and related records, and the incident
list.

## Acceptance criteria

- [ ] AC1 - Each release in `context.deployments` appears in the "Deviation" section as one
  sentence with service, release, and minutes before or after the start. A dependency's
  release says it is a dependency. With no release the block is hidden → `auto:test`
- [ ] AC2 - The deviation chart draws a thin line at each release time inside the chart
  range, and its text alternative names the release → `auto:test`
- [ ] AC3 - `GET /api/incidents/v1/<id>/difference/` returns `incident-difference.v1`: up to
  five rows ranked by lift, each with dimension, value, share in the incident window,
  share in the normal window and the record counts behind them. Every row is traceable to
  the evidence query (window bounds, services, counts) → `auto:test`
- [ ] AC4 - The difference endpoint returns rows only when both windows have at least the
  minimum number of records, and otherwise says which window is short; it never invents a
  share → `auto:test`
- [ ] AC5 - `GET /api/incidents/v1/<id>/similar/` returns `incident-similar.v1`: up to three
  earlier incidents in the same workspace and environment with the same root service and
  lead metric, newest first, each with started and resolved time, duration and how it was
  resolved. The incident itself is never listed → `auto:test`
- [ ] AC6 - Both endpoints use the incident detail read access and its `environment` and
  `service` parameters. An incident in another workspace, another environment or without
  the requested service returns 404. Evidence outside the incident's services or windows
  never affects the difference rows → `auto:test`
- [ ] AC7 - The "What happened" list shows every timeline entry and release as a plain
  sentence with time, in Turkish and English, outside the decision record → `auto:test`
- [ ] AC8 - All new copy passes the copy guard (no semicolons, no label colons, no method or
  detector names) → `auto:test`
- [ ] AC9 - `npx vue-tsc --noEmit` and `npx vitest run` pass in `frontend/`, and the backend
  test suite passes → `auto:check`
- [ ] AC10 - On a demo incident with a release fault, the page shows the release sentence,
  the chart line, a difference row naming the release and the plain timeline, in light
  Turkish and dark English → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| backend incidents | difference and similar-incident queries in `incidents/`, two read views, two routes |
| backend tests | tests for both contracts, scope and short-window behaviour |
| frontend incident page | release sentences, "What is different", "Similar past incidents", "What happened" in `IncidentWorkspace.vue` |
| frontend chart | release lines in `MetricChart.vue` through `IncidentMetricPanel.vue` |
| frontend types and copy | contract types in `incidents/types.ts`, timeline sentences in `incident-timeline.ts` |
| docs | API contracts for `incident-difference.v1` and `incident-similar.v1` |

## Open questions

Resolved on 2026-12-12 when the user approved the spec as proposed:

1. Endpoint-level comparison stays out. A telemetry spec opens only if the first version
   proves useful.
2. For an incident whose raw records are gone, the page says the records are no longer
   kept. Nothing extra is stored.
3. The normal window is the 60 minutes before the incident start, minus flagged windows.
4. A bad record is an error log or a span slower than the service's normal p95.
5. Similar incidents look at every kept incident.
