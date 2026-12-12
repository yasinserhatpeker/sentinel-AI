---
slug: observability-gaps-plan
title: Closing the gaps an observability buyer asks about, starting with alert rules and paging
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-12 12:05
updated: 2026-12-12 12:40
branches: core-development
---

# Closing the gaps an observability buyer asks about, starting with alert rules and paging

## Problem

The 12 Dec user review compared Sentinel with what a team choosing an observability tool
expects. Detection, incidents and setup are solid. The gaps that would come up in an evaluation:

- Only automatic deviation detection; no rule a team writes itself ("error rate above 2 % for
  5 minutes") and no way to silence alerts during maintenance.
- Notifications reach only the in-app inbox, Slack and Teams; no e-mail, no webhook, no paging
  tool, so nobody can be woken at night.
- No deploy or change markers on charts.
- Time range stops at 24 hours; no 7 or 30 days, no custom range.
- Traces are ingested but there is no view of one slow request; no log samples.
- No service-level objectives or error budget.
- No notes on an incident and no shareable summary when it closes.
- No environment picker although setup sends `deployment.environment.name`.
- New accounts see only empty screens until a service is connected.
- The landing page has no price, no docs, status, changelog or data-retention page, and its
  12 screenshots show the dashboard before the refresh.

This spec plans all of them and scopes the first piece for implementation. Each later piece gets
its own spec when it starts.

## Scope

**In (phase 1, implemented under this spec):**

- Alert rules per workspace and environment: a metric Sentinel already stores, a service or
  all services, a comparison and threshold, a duration; a rule that holds opens an incident through
  the existing incident flow, marked as coming from a rule.
- Maintenance windows: a time range and services during which rules and detection do not notify;
  incidents are still recorded.
- Two channels: e-mail and a signed generic webhook (which also covers paging tools that accept
  webhooks), next to Slack and Teams.

**Out (planned below as later specs):** deploy markers, longer ranges, trace view, log samples,
SLOs, incident notes and summaries, environment picker, demo data for new accounts, landing
pricing/docs/screenshots. Native PagerDuty/Opsgenie integrations stay out until the webhook is used.

**Existing behaviour preserved:** detection and correlation, auto-resolve, notification
preferences, roles (only owner/admin manage rules, windows and channels).

## Acceptance criteria

- [ ] AC1 — Alert rule CRUD is scoped to workspace and environment, validated (known metric,
  bounded threshold and duration, ≤ 50 rules per workspace) and audited → `auto:test`
- [ ] AC2 — A rule that holds for its duration opens or joins an incident with the rule as its
  traceable cause; it resolves with the existing quiet rule → `auto:test`
- [ ] AC3 — During a maintenance window no notification is sent for the covered services; the
  incident timeline says it was silenced → `auto:test`
- [ ] AC4 — E-mail and webhook channels: webhook payload is versioned, signed (HMAC) and bounded;
  delivery retries with backoff and never logs the secret or full payload → `auto:test`
- [ ] AC5 — Settings screens for rules, windows and the two channels, in TR and EN, with empty
  states and a "send test" action → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| backend models | `AlertRule`, `MaintenanceWindow`; two new `NotificationChannel` kinds |
| backend tasks | rule evaluation in the existing per-minute pipeline |
| backend API | rules, windows, channel test |
| frontend | Settings sections, incident source label |
| docs | data inventory, retention, webhook contract |

## Roadmap after phase 1

Proposed order, each its own spec. Size is a rough guess.

| # | Piece | Why | Size |
|---|---|---|---|
| 2 | Demo project for new accounts and a connection troubleshooter in Setup | Evaluation without data is impossible | M |
| 3 | Deploy markers (API + OTel resource `service.version` change) on charts and incidents | Most common cause of incidents | S–M |
| 4 | Landing: new screenshots, plan comparison, limits stated plainly, docs and retention pages | Buying decision | M |
| 5 | 7 d / 30 d / custom range with downsampled storage | Weekly comparison | M |
| 6 | Incident notes and a closing summary to copy or export | Team handover and postmortems | S–M |
| 7 | Environment picker | Already in the data | S |
| 8 | SLOs and error budget | What managers look at | L |
| 9 | Trace view for a slow request | Ingested data, no screen | L |
| 10 | ~~Log samples at incident time~~ | Dropped: keeps the privacy promise | — |

## Open questions

Resolved 2026-12-12. The user asked the agent to choose the most sensible option for each:

1. Order stays as in the roadmap. Alert rules and paging come first because they are the first
   thing an evaluating team asks about. The demo project (3) moves up to second place.
2. E-mail goes through SMTP settings taken from the environment. No provider is built in.
3. No price is shown while there is no billing. The landing page states plainly what Premium
   adds and keeps "contact us".
4. Logs stay out and the "log texts are discarded" promise stays. Piece 10 is dropped unless
   this decision changes.
