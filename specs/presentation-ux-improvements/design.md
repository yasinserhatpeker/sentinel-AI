---
slug: presentation-ux-improvements
title: Plain incident suggestions, a calmer incident list, live detection notice, spread diagram, accessibility and yesterday comparison
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-05 14:35
updated: 2026-12-09 14:10
---

# Design — Plain incident suggestions, a calmer incident list, live detection notice, spread diagram, accessibility and yesterday comparison

## Approach

**1. Analysis text.**
- `_restore_service_aliases` becomes `_restore_aliases(result, services, deployments)`. It uses `re.compile(r"\b(service|deployment)_(\d+)\b", re.IGNORECASE)`, maps lowercase keys and leaves unknown indexes unchanged.
- The analysis serializer applies the same function on read, using `analysis.context["services"]` and the deployment list derived from the context exactly as `_free_provider_context` derives it.
- Tone rules in the instructions:
  - Removed: "State uncertainty." and "claim a definitive diagnosis".
  - Added: "Write direct, plain, spoken Turkish (for example '-yor', '-dı' forms, not '-mektedir'). Do not add hedging phrases or disclaimers. The interface already presents this as the probable cause."
  - Kept: "Never recommend automatic remediation", untrusted-context, evidence-ID and availability rules.
- `result["prompt_version"] = "root-cause-prompt.v2"` is set after validation.

**2. Incident list.**
- The default tab is `open`.
- `visible` is split into `recent` (started_at ≥ now − 24 h) and `older`.
- `older` renders inside `<details>`, closed by default. It opens automatically when the selected incident is in it.

**3. Detection notice.**
- `DashboardLayout` watches `overview.active_fault_count + recovering_fault_count`, already polled by the overview store.
- While it is above 0, a 10 s timer loads the experiment list, the anomalies for the experiment's service since it started, and the incidents since it started.
- When the first match appears for an experiment ID not yet announced (kept in a Set in memory and `sessionStorage`), it shows `DetectionNotice`:
  - `role="status"`, dismiss button, link.
  - The time to detection is computed exactly as `experimentOutcome` computes it today.
- The timer stops when no experiment is active.

**4. Spread diagram.**
- Pure layout function `spreadLayout(services, root, dependencies, firstSeen)` returns columns and edges, with unit tests.
- An inline SVG component renders it with theme colours, `role="img"` and an `aria-label` sentence ("orders-api'den başladı, payments-api ve inventory-api'ye yayıldı").

**5. Accessibility.**
- A browser script audits text contrast against the resolved background, and checks focus visibility by tabbing through each page.
- Fixes go into CSS tokens and component styles. Findings and fixes are listed in tasks.md.

**6. Yesterday comparison.**
- `ServiceDetailView` fetches the same metric and bucket for `[start − 24 h, end − 24 h]` only while the toggle is on.
- Timestamps are shifted by +24 h, so the line aligns with today's.
- `HoverChart` gets an optional `reference` series drawn as a dashed, muted path, with gaps for missing buckets.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour:
  - No new stored data.
  - `prompt_version` is one extra key inside the existing `IncidentAnalysis.result` JSON.
  - The yesterday series reads existing aggregates within the 24-hour range the endpoint already allows.
- Migration required: no

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope:
  - Existing `IsDashboardUser` endpoints only, with environment `local` and an explicit service and time range on every query.
  - The notice polls only while an experiment is active.
- Denial behaviour: Unchanged. On 401/403 the notice stays hidden and the existing session handling applies.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths:
  - None new.
  - Read-time alias restore returns a transformed copy and never writes the row.
- Audit and safe logging decision: No new log lines. The real service names are already shown in the UI.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls:
  - `root-cause-context.v1` and `root-cause-provider-context.v1` are unchanged.
  - The new `prompt_version` key records `root-cause-prompt.v2` for traceability.
- Redaction and external-egress decision:
  - Unchanged. The provider still receives only aliased, bounded context.
  - Aliases are reversed locally after the response.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback:
  - Polling is bounded to 10 s and only runs while an experiment is active.
  - Fault-injection controls are unchanged.
  - Rollback is a revert of the commit. No data migration is involved.

## Probe findings

- `backend/demo/incident_analysis.py:250`: the pattern `\bservice_\d+\b` is case-sensitive, so `Service_4` from the provider is not restored. Deployment aliases are never restored.
- `backend/demo/incident_analysis.py:330`: the instructions contain "State uncertainty" and "Never … claim a definitive diagnosis". These produce hedged prose.
- `IncidentAnalysis.context` stores `services`, so read-time restore is possible without new data.
- `SystemOverviewResponse.dependencies` already exposes the dependency edges used by correlation.
- `TelemetrySeriesQuerySerializer` accepts any aware range up to 24 h, so a shifted query needs no API change.
- Experiment polling exists only in `ExperimentsView`.

## Rejected alternatives

| Option | Why not |
|---|---|
| Rewrite stored analyses in a data migration | Agents do not create migrations. A read-time restore is reversible. |
| Remove the "probable" framing entirely | The analysis must stay advisory (project invariant). Only the hedged tone goes. |
| Server-sent events for the notice | That would be a new endpoint and contract. Bounded polling while an experiment runs is enough for a demo. |
| Hide old incidents | They would disappear from view. A collapsed group keeps them one click away. |

## API and data contract

- Endpoint(s): none new.
- Event/schema fields: `IncidentAnalysis.result.prompt_version` (string, optional, new results only).
- Query parameters and response shape:
  - The series endpoint is called with a shifted `start`/`end`.
  - The analysis output text has aliases restored.
- Compatibility: The frontend ignores unknown result keys. Older results without `prompt_version` remain valid.

## Impact analysis

- Changed:
  - Analysis prompt and alias restore.
  - Incident list grouping.
  - New notice and diagram components.
  - Service chart reference line.
  - CSS tokens and focus styles.
- Possibly affected:
  - Copy tests.
  - Analysis tests asserting the instructions.
  - Visual spacing of the incident list.
- Risk:
  - The provider may still hedge occasionally. The prompt cannot guarantee tone.
  - Colour-token changes affect both themes.
- Recommendation: Implement in the order 1 → 2 → 3 → 4 → 6 → 5, so the accessibility audit runs last over the new parts too.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-05 | `<html>` takes the destination screen's base colour (`data-stage`: light, dark or login) during page transitions | The crossfade showed the unstyled white root between the landing and the login or contact screens |
| 2026-12-05 | Smaller lead sentences and headings: dashboard lead sentence 18–21px, incident title 20px, service title 22px, setup usage 24px; landing hero 34–56px, section titles 28–40px, plan names 19px, plan price 32px; signup and contact titles 30–46px, their form titles 24–30px, their intros 16px. Logo, access CTA, landing contact section, contact form fields and login unchanged | User feedback: large titles and texts stood out too much |
| 2026-12-09 | Detector and model identity stay in the stored decision and the terminal report, not in the UI | End users meet Sentinel; traceability is kept in the data |
| 2026-12-05 | One spec for six presentation items | They share screens and a single verification pass |
| 2026-12-05 | Read-time alias restore instead of rewriting rows | No migration, no mutation, reversible |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `backend/.ai/`, `frontend/.ai/app.md`
