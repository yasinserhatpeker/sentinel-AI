---
slug: enterprise-readiness
title: Enterprise readiness roadmap: SSO, roles and audit, notifications, real systems, deployment, reliability and compliance
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-10 09:22
updated: 2026-12-11 16:00
---

# Design — Enterprise readiness roadmap

## Approach

This is an umbrella spec. It fixes the order and the decisions the seven items share,
then each item gets its own three-file spec with its own gates, tests and archive. An
item's spec may not contradict a decision here without updating this decision log.

| # | Item | Depends on | Size |
|---|---|---|---|
| 1 | Roles and audit | — | M |
| 2 | Notifications | 1 (audit of rule changes) | M |
| 3 | SSO (OIDC) | 1 (group to role mapping) | M |
| 4 | Real systems and pilot | 2 (alerts reach the pilot team) | M–L |
| 5 | Helm deployment | 4 (settings proven outside the demo) | M |
| 6 | Reliability | 5 (replicas, probes) | M |
| 7 | Compliance documents | written alongside 1–6 | S |

Shared rules every item follows:

- **Scope.** Every new record belongs to one workspace. Every query filters by it, as
  telemetry and incidents do today.
- **Audit.** Each item's state-changing endpoints write an audit entry through one
  writer function: actor, action, target type and ID, workspace, time, correlation ID,
  and a bounded change summary without secrets or telemetry values.
- **Secrets.** OIDC client secrets, webhook signing keys and SMTP credentials live in
  environment or a secret manager. Stored webhook secrets are encrypted at rest.
- **Egress.** Notifications carry the incident title, severity, services, start time and
  a dashboard link. They carry no metric values, logs, traces or finding text by default.
- **Compatibility.** Existing API fields stay. New fields are additive. Local sign-in
  stays available.

## Blocking decisions

These gates apply to the roadmap's shared rules. Each item's spec confirms them again for
its own changes.

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: audit entries and notification rules
  are owned by a workspace and deleted with it. Audit entries are kept one year by
  default, set per workspace (open question 7, resolved 2026-12-11).
- Migration required: yes, in items 1, 2 and 3 (new models and a role value). Agents do
  not generate migration files.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: JWT stays the API credential. OIDC sign-in issues the same JWT
  after the provider's token is verified. Role checks move from the global
  `dashboard_role` to the membership role of the workspace being read.
- Denial behaviour: a user without membership in the workspace gets 404 for its records,
  as scoped views do today; a `viewer` gets 403 on any state change.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: incident status, analysis request, membership, ingestion key,
  fault experiment, notification rule, workspace setting, sign-in and sign-out.
- Audit and safe logging decision: one audit writer, called in the same transaction as
  the change. Logs keep correlation IDs and never secrets, tokens or personal data
  beyond the user ID.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: no change to the telemetry schemas in this
  roadmap. Item 4 may add onboarding settings, not new metric names.
- Redaction and external-egress decision: notifications follow the egress rule above.
  External LLM calls stay off; nothing is sent to an LLM provider. Audit entries never leave
  the deployment except through an owner's explicit export.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: notification delivery
  retries with backoff and an idempotency key per incident and event. Fault injection
  stays disabled outside demo and test environments in the Helm chart by default. Each
  item ships behind a setting that can be turned off.

## Probe findings

- `backend/config/settings.py:89–103` — DRF uses `JWTAuthentication`, 10-minute access
  and 1-day rotating refresh tokens with blacklist; minimum password length 12.
- `backend/sentinel/auth/permissions.py:10` — `dashboard_role` is global: superuser means
  `developer`, operator group or any membership means `operator`. No per-workspace role
  check, no read-only role.
- `backend/sentinel/models/workspaces.py:19–45` — plans `free`/`premium`/`enterprise`;
  membership roles `owner`/`operator`; ingestion keys are hashed.
- `backend/sentinel/models/incidents.py:44` — `IncidentTimelineEvent` records incident
  changes only.
- `backend/config/settings.py:7`, `backend/sentinel/tasks.py:81` — raw telemetry retention,
  3 days by default, with a delete task.
- No SSO library, notification sender or Kubernetes manifest in the repository.
- `docker-compose.yml` — the only deployment, single replica per service.

## Rejected alternatives

| Option | Why not |
|---|---|
| One spec that implements all seven items | Too large to review or archive; items have different owners, risks and gates |
| SAML first | More complex, and OIDC covers the common providers |
| Send incident details, metrics or finding text in notifications by default | Telemetry egress to chat tools; a summary and link are enough |
| Build a managed SaaS first | Needs operations, billing and a data-hosting decision before any customer; a Helm chart serves both later |

## API and data contract

Defined per item. Fixed here:

- Audit entry fields: `id`, `workspace`, `actor` (user ID or machine principal),
  `action` (dotted verb, for example `incident.status_changed`), `target_type`,
  `target_id`, `occurred_at`, `correlation_id`, `summary` (bounded JSON, no secrets).
- Roles: `owner`, `admin`, `operator`, `viewer` (resolved 2026-12-11).
- Notification events: `incident.opened`, `incident.severity_raised`,
  `incident.resolved`.

## Impact analysis

- Changed: authentication, permissions, workspace models, background tasks, frontend
  settings screens, deployment files, CI.
- Possibly affected: every scoped view (role checks), the dashboard's role-dependent
  actions, the runtime smoke test.
- Risk: the role change touches every endpoint, and a wrong default could lock users
  out or open writes to viewers. Item 1 needs a test per state-changing endpoint.
- Recommendation: start with item 1 and its endpoint-by-endpoint permission tests.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-10 | Opened as a draft umbrella roadmap after the advisor asked about selling the product; the user wants all seven items integrated over time | Presentation feedback, 2026-12-10 |
| 2026-12-10 | Stays draft. The user will take the items one at a time, each done thoroughly, after the current priority: LLM root-cause accuracy and detection model strength (`fault-separation-analysis-accuracy`, `memory-pressure-detection`) | User decision, 2026-12-10 |
| 2026-12-11 | Order changed: `demo-services-decoupling` first (customer connects by key only, demo in its own repository, this repository keeps only SentinelAI), then roles and audit, notifications (Slack and Teams first), SSO, and a new item, two-step verification | User decision: step by step, no work on everything at once |
| 2026-12-11 | Draft restored on a fresh branch from `core-development`; paths updated to the `sentinel` package; the external LLM is off, so the subprocessor list and egress rules no longer name an LLM provider. The final evaluation (`final-evaluation`) runs in parallel and keeps priority for the 24.12.2026 milestone | User asked to start the enterprise work |
| 2026-12-11 | User approved the roadmap with all seven recommendations; shared gates confirmed at roadmap level, each item's spec confirms them again for its own changes | Answers to open questions 1-7 |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`
- `backend/config/settings.py`, `backend/sentinel/auth/permissions.py`, `backend/sentinel/models/workspaces.py`,
  `backend/sentinel/models/incidents.py`, `backend/sentinel/tasks.py`, `docker-compose.yml`
