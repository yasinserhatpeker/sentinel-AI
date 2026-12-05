---
slug: saas-workspaces-signup
title: Workspaces, self-service signup, per-workspace ingestion keys and a three-service free tier
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-05 14:59
updated: 2026-12-05 15:20
branches: feature/saas-workspaces-signup → main
---

# Workspaces, self-service signup, per-workspace ingestion keys and a three-service free tier

## Problem

SentinelAI is to be offered as SaaS, but today it is a single-tenant local demo:

- **No tenancy:** there is no workspace concept. Every telemetry, detection and incident row belongs to one implicit tenant, with environment `local`.
- **No self-service accounts:** an administrator creates users and assigns the `sentinel-operator` group. Nobody can sign up.
- **One shared ingestion identity:** all services send telemetry with one key. Usage cannot be attributed or limited per customer.
- **Landing page gaps:** there are no plans, no FAQ, and only a single "Ekiple görüş" contact path.

The project invariant "Tenant, service and environment scope are explicit on every telemetry and incident query" cannot hold without a tenant.

## Scope

**In:**

1. **Workspaces.** A `Workspace` owns every telemetry, detection, model, incident, experiment and evaluation row.
   - Existing data moves to a `demo` workspace.
   - A user belongs to one workspace in v1, through a membership with a role.
2. **Superuser access.**
   - The superuser (the presenter account) can open every workspace.
   - It lands on `demo` by default and switches workspaces from the top bar.
   - Its access is recorded per request through an explicit workspace header.
3. **Self-service signup.**
   - The public `/kayit` page creates an active user (email + password), a `free` workspace and an owner membership, then signs the user in.
   - Signup is throttled and CSRF-protected. Passwords pass Django's validators.
4. **Plans.**
   - `free`: 3 services, `premium`: 25 services, `enterprise`: unlimited.
   - A service is a distinct `(environment, service)` pair seen by the workspace.
   - There is no payment. The plan is changed by an administrator command. "Premium'a geç" and enterprise go to the contact page.
5. **Per-workspace ingestion keys.**
   - An owner creates and revokes keys on a new dashboard page, `/kurulum`.
   - The secret is shown once and stored only as a hash.
   - OTLP and JSON ingestion resolve the workspace from the key.
   - The existing collector key maps to `demo`.
6. **Quota enforcement at ingestion.**
   - A batch that would add a service beyond the plan limit is rejected with `workspace_service_limit_reached`. It fails closed, and no part of the batch is stored.
   - Known services keep flowing.
7. **Workspace scope everywhere.**
   - Every API query filters by the request's workspace.
   - Every Celery task runs per workspace.
   - Correlation locks are per workspace and environment.
   - Detector models are per workspace and service.
8. **Environments.**
   - Workspaces other than `demo` may name environments matching `^[a-z][a-z0-9-]{0,31}$`, for example `production` or `staging`.
   - Fault experiments stay limited to the `demo` workspace and its `local` environment.
9. **Landing page.**
   - A plans section: Ücretsiz / Premium / Kurumsal.
   - "Kayıt ol" for individuals and "Ekibimizle görüşün" for organisations.
   - An FAQ section at the bottom.
10. **Dashboard.**
    - `/kurulum` shows the plan, service usage ("2 / 3 servis"), ingestion keys and an OTLP snippet.
    - A new workspace with no data sees a clear first-steps state instead of empty charts.

**Out:**
- Payments, invoices and self-service upgrades.
- Email verification and password reset, since there is no mail infrastructure (see open questions).
- Several workspaces per user, and inviting members.
- Per-plan retention.
- Single sign-on.
- Changes to the login screen. It stays visually untouched. A signed-in user is redirected as today.

**Existing behaviour preserved:**
- The demo stack, its five services, the collector and all current data keep working inside `demo`.
- Detection, correlation and analysis contracts are unchanged, except that their inputs are scoped by workspace.
- The superuser sees exactly what it sees today when `demo` is selected.

## Acceptance criteria

**Workspaces and data scope**
- [ ] `assign_demo_workspace` attaches every existing row to `demo` idempotently and reports counts. → `auto:test`
- [ ] A user of workspace A gets 404 for B's incident, anomaly, experiment, series and trace, and B's data never appears in A's lists or overview. → `auto:test`
- [ ] Celery tasks materialize, score, correlate and purge per workspace. Two workspaces with the same service name do not mix. → `auto:test`

**Superuser**
- [ ] The superuser defaults to `demo`, can select any workspace, and an unknown workspace header fails closed. → `auto:test`

**Signup**
- [ ] Signup creates the user, a `free` workspace and an owner membership, and starts a session. Duplicate email, weak password and missing CSRF are rejected. Repeated attempts are throttled. → `auto:test`

**Ingestion keys and quota**
- [ ] A key is shown once, stored hashed, can be revoked, and a revoked key is rejected. → `auto:test`
- [ ] A free workspace accepts telemetry from 3 services. A batch introducing a 4th is rejected with `workspace_service_limit_reached` and stores nothing. The 3 known services keep being accepted. → `auto:test`
- [ ] The demo collector still ingests into `demo` with its existing key. → `auto:test` + `manual:api`

**Frontend**
- [ ] Landing shows plans and the FAQ. "Kayıt ol" leads to `/kayit` and "Ekibimizle görüşün" to the contact page. Login is visually unchanged. → `manual:ui`
- [ ] `/kurulum` shows the plan, usage, keys and the snippet. A new workspace sees its first-steps state. → `auto:test` + `manual:ui`

**End to end**
- [ ] Sign up, create a key, send OTLP from 3 services, see them on the dashboard, then a 4th is refused and the usage reads "3 / 3 servis". → `manual:api` + `manual:ui`

**Checks**
- [ ] The backend suite, `npx vitest run` and `npm run build` pass. → `auto:test`, `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/models/` | New `Workspace`, `WorkspaceMembership`, `IngestionKey`, `WorkspaceService`. Nullable `workspace` FK on telemetry, detection, incident, experiment and evaluation models. |
| `backend/demo/management/commands/` | `assign_demo_workspace`, `set_workspace_plan` |
| `backend/demo/access.py`, new `workspaces.py` | Workspace resolution, membership roles, superuser selection |
| `backend/demo/views/*`, `incidents.py`, `telemetry_pipeline/`, `detection/`, `tasks.py` | Workspace filter on every query and task, per-workspace locks and models |
| `backend/demo/machine_authentication.py`, `otlp_ingestion.py`, `views/ingestion.py` | Key-based workspace resolution and quota check |
| `backend/demo/auth_views.py`, `urls.py` | Signup endpoint. Workspace, usage and keys endpoints. |
| `telemetry/collector-config.yaml` | Unchanged header. The existing key is registered as the demo workspace's key. |
| `frontend/src/components/public/` | Plans, FAQ, `SignupPage.vue` |
| `frontend/src/views/`, `router`, `stores/` | `/kayit`, `/kurulum`, workspace store, superuser switcher, first-steps state |

## Resolved questions

All five recommendations below were approved on 2026-12-05.


1. **A batch that would add a service over the limit.** Recommendation: reject the whole batch (fail closed, as the ingestion invariant says). The alternative is to drop only the new service's records and accept the rest as an OTLP partial success.
2. **Email verification.** Recommendation: none in v1, since there is no mail infrastructure. The account is active at once, and signup is throttled per IP.
3. **Premium limit.** Recommendation: 25 services, with enterprise unlimited. There is no payment. "Premium'a geç" goes to the contact page.
4. **FAQ items are questions.** The copy rule says "no question headings". Recommendation: the section heading stays "Sıkça sorulan sorular" and the items are written as questions, as an FAQ requires. No other heading becomes a question.
5. **Migrations.** Agents do not generate migrations. Recommendation:
   - The new models and nullable FKs are listed in design.md.
   - You generate and apply the migration locally.
   - `assign_demo_workspace` then backfills.
   - Making the FKs non-null is a later, separate step.
