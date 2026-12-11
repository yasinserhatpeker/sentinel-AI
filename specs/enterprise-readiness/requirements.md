---
slug: enterprise-readiness
title: Enterprise readiness roadmap: SSO, roles and audit, notifications, real systems, deployment, reliability and compliance
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-10 09:22
updated: 2026-12-11 16:00
branches: feature/enterprise-readiness → core-development
---

# Enterprise readiness roadmap

## Problem

SentinelAI's advisor asked during the 2026-12-10 thesis presentation whether the product
could be sold. A company buyer expects capabilities the demo does not have yet. The base
exists: workspaces with members and services, plans `free`/`premium`/`enterprise`, JWT
sign-in with rotating refresh tokens, hashed ingestion keys, a raw-telemetry retention
job, a built-in root-cause finding with external LLM calls off by default, and traceable detection decisions. Seven gaps
remain:

1. **Single sign-on.** Sign-in is local username and password only. Companies expect
   their identity provider (Microsoft Entra ID, Okta, Google Workspace).
2. **Roles and audit.** Workspace roles are `owner` and `operator`; there is no read-only
   role. State changes are recorded only in incident timelines, not in a general audit
   trail that answers who changed what and when.
3. **Notifications.** Nothing leaves the dashboard. An incident is seen only by someone
   who is looking at it.
4. **Real systems.** OpenTelemetry ingestion exists, but the product has run only against
   the five demo services and their traffic.
5. **Deployment.** Docker Compose only. No managed (SaaS) or customer-hosted package.
6. **Reliability.** No documented backup and restore, high availability or service-level
   commitment.
7. **Compliance documents.** No KVKK/GDPR notice, data processing agreement template or
   security overview for a buyer's review.

## Scope

**In (this spec):** a roadmap that orders the seven items, fixes their shared decisions,
and defines when each is done. Each item is implemented under its own spec, opened when
that item starts, which links back here.

**Out:**

- Implementation code in this spec.
- Formal certifications (ISO 27001, SOC 2). Item 7 prepares documents only.
- Billing and payment.
- Local LLM hosting or fine-tuning (project invariant).
- Automatic remediation (project invariant: model output is advisory).

**Existing behaviour preserved:**

- Local sign-in keeps working for development and for customers without an identity
  provider.
- Tenant, service and environment scope stays explicit on every query.
- Fault injection stays limited to demo and test environments.
- External LLM calls stay off (`INCIDENT_LLM_ENABLED=false`); no incident context leaves the
  deployment by default.

## Acceptance criteria

Each item counts as done when its own spec is archived and the criterion below holds.

- [ ] SSO: a user signs in through an OIDC provider; the workspace and role come from
      the provider's groups or an invitation; a removed user loses access at the next
      token refresh → `auto:test`, `manual:ui`
- [ ] Roles and audit: a `viewer` role reads but cannot change anything; every state
      change (incident status, analysis request, member, key, fault experiment, setting)
      writes an audit entry with actor, action, target, time and request correlation ID;
      owners can read and export the trail for their workspace only → `auto:test`
- [ ] Notifications: incident opened, severity raised and resolved reach Slack, Microsoft
      Teams, e-mail or a signed webhook per workspace rule, at most once per incident and
      event, with no telemetry values beyond the summary → `auto:test`, `manual:api`
- [ ] Real systems: a documented onboarding connects a non-demo OpenTelemetry service;
      detection runs on it without demo-specific settings; a pilot records the results →
      `manual:api`
- [ ] Deployment: a Helm chart installs the stack on Kubernetes with external
      PostgreSQL and Redis; the Compose topology keeps working; CI renders and
      lint-checks the chart → `auto:check`, `manual:api`
- [ ] Reliability: documented and tested backup and restore of PostgreSQL; the API and
      workers run with more than one replica without duplicate tasks; health and
      readiness endpoints exist; target availability and recovery objectives are written
      → `auto:test`, `manual:api`
- [ ] Compliance: KVKK notice, data processing agreement template, subprocessor list
      (no LLM provider while the external path is off) and a security overview are in `docs/` and match
      the code → `manual:ui`
- [ ] Backend and frontend suites and CI checks pass for each item → `auto:check`

## Affected areas

| Area | Planned change (in each item's spec) |
|---|---|
| `backend/config/settings.py`, `backend/sentinel/auth/permissions.py` | OIDC sign-in, role checks |
| `backend/sentinel/models/workspaces.py` | `viewer` role, identity-provider link, notification rules |
| `backend/sentinel/` new audit package | Audit trail model, writer and export |
| `backend/sentinel/tasks.py` | Notification delivery with retry and idempotency |
| `frontend/src/` | Sign-in choice, role-aware UI, audit and notification settings |
| `deploy/helm/` (new) | Kubernetes chart |
| `docs/` | Onboarding, operations, backup/restore, compliance documents |
| `.github/workflows/ci.yml` | Chart lint |

## Delivery order (user decision, 2026-12-11, replaces answer 1 below)

One step at a time, each finished before the next starts:

0. **Foundation, before any enterprise item:** spec `demo-services-decoupling`.
   - A customer connects with a key in their own `.env`; SentinelAI never sees their code.
   - The demo microservices move to their own repository and connect the same way.
   - This repository keeps only SentinelAI: telemetry, detection model, incidents and
     findings. Training continues on the demo data.
   - This absorbs most of item 4 (real systems); the pilot with a real customer stays item 4.
1. Roles and audit (`workspace-roles-and-audit`, PR open). Includes the super-admin role over
   teams.
2. Notifications: Slack and Microsoft Teams first, then e-mail and the signed webhook. The
   dashboard is no longer the only place an incident is seen.
3. SSO (OIDC).
4. **Two-step verification (new item 8):** TOTP for local sign-in. With SSO, the identity
   provider's MFA applies.
5. Then real-system pilot, deployment, reliability; compliance documents alongside.

## Open questions

None. Resolved 2026-12-11 by the user, who accepted every recommendation:

1. **Order.** Roles and audit, notifications, SSO, real systems (pilot), deployment,
   reliability; compliance documents written alongside.
2. **SSO protocol.** OIDC first (Entra ID, Okta, Google Workspace); SAML only on a buyer's
   request.
3. **Roles.** `owner`, `admin`, `operator`, `viewer`. `admin` manages members, keys and
   notifications but cannot delete the workspace or change its plan; `viewer` reads only.
4. **First notification channels.** Slack and Teams first (user, 2026-12-11), then e-mail and a signed generic webhook;
   PagerDuty and Opsgenie through the webhook until asked for.
5. **Deployment target.** Customer-hosted Helm chart first; a managed service later on the
   same chart.
6. **Plan gating.** SSO and audit export are `enterprise`-only; the read-only role and
   notifications are on every plan.
7. **Audit retention.** One year by default, set per workspace, longer than raw telemetry,
   never sent outside the deployment except through an owner's export.
