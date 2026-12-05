---
slug: plan-project-limits
title: Plans differ by project count only, an upgrade path at the limit and plan cards without prices
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-05 20:26
updated: 2026-12-05 20:50
branches: feature/plan-project-limits
---

# Plans differ by project count only, an upgrade path at the limit and plan cards without prices

## Problem

`multi-project-workspaces` limits an owner to one *free* project and does not count premium
projects at all, so a premium customer can open any number of projects. The user asked on
2026-12-05 for a clear rule per plan: free one project, premium five projects, enterprise
by agreement with the team. The landing page also shows "0 ₺" on the free plan, which the
user finds off-putting, and the plan cards should state the project counts instead of
prices. A customer who reaches the limit should be told how to get more. Later the same day the user
added that a service limit makes no sense: plans differ only in the number of projects, and
enterprise pricing is agreed with the team by project count.

## Scope

**In:**

- **Account plan.** An account's plan is the highest plan among the projects it owns
  (enterprise > premium > free). No new table: the plan stays on the workspace, as today.
- **Project limit.** Free 1, premium 5, enterprise no limit. All owned projects count,
  whatever their own plan. The superuser has no limit. The check stays under the existing
  row lock.
- **New project plan.** A new project gets the account plan, so the five premium projects
  each have the premium service limit.
- **Errors.** At the limit the API answers 409 `project_limit_reached`. The client reads the
  plan and limit from the list response. The old `free_project_limit` code is replaced.
- **List response.** `GET /api/workspaces/v1/` adds `account: {plan, project_count,
  project_limit}` (additive, still `workspaces.v2`).
- **Plan command.** `set_account_plan <email> <plan>` sets every project the user owns, so
  an upgrade is one step. `set_workspace_plan` stays for single projects.
- **Project menu.** "Yeni proje" shows "1 / 1 proje" style usage. At the limit it opens a
  short dialog instead of the name field: free → "Ücretsiz planda bir proje açabilirsiniz.
  Daha fazla proje için Premium'a yükseltin." with a "Premium'a yükseltin" link to
  `/contact?interest=monitoring`. Premium → "Premium planda beş proje açabilirsiniz. Daha
  fazlası için ekibimizle görüşün." with a link to `/contact`.
- **Upgrade button.** The dashboard top bar shows "Premium'a yükseltin" to free accounts
  that own a project, linking to `/contact?interest=monitoring`. Operators without a
  project of their own and the superuser do not see it (approved 2026-12-05).
- **No service limit.** Every plan monitors any number of services. Ingestion keeps
  registering services for the usage list but never refuses a batch. The service limit
  code, the 403 `workspace_service_limit_reached` answer and the Kurulum meter and limit
  banner are removed. The API keeps `service_limit` as `null` so the `workspace.v1`
  contract does not change.
- **Rename from the list.** Each project in the menu that the user owns (every non-demo
  project for the superuser) gets a pencil button that renames it without switching to it.
  The existing `PATCH /api/workspaces/v1/current/` is reused with that project in the
  `X-Sentinel-Workspace` header, so the server keeps its owner and demo checks. The menu
  detail and the Kurulum service list no longer show the environment name ("local").
- **Menu title and offer.** The menu trigger reads "Projeler" with the selected project's
  name below it. At the plan limit the "Yeni proje" item becomes the offer itself
  ("Premium'a yükseltin" for free, "Ekibimizle görüşün" for premium) and opens the contact
  form. The Kurulum link reads "Daha fazla proje için Premium'a yükseltin". The side
  navigation no longer shows the open-incident count next to "Olaylar". The menu shows project names
  without the letter badges.
- **Landing plans.** Remove the price and period lines from all three cards, in Turkish and
  English. Each card lists the project count first and says services are unlimited:
  Ücretsiz "1 proje", Premium "5 proje", Kurumsal "Proje sayısına göre fiyatlandırma" with
  the CTA "Bizimle görüşün". The FAQ drops the "three services" question and the free plan
  answer mentions one project. The signup page no longer promises "3 servis".

**Out:**

- Payments, invoices and self-service upgrades. Upgrades stay a manual step after contact.
- Deleting or archiving projects.
- Billing by project count. Enterprise prices are agreed by the team outside the product.

**Existing behaviour preserved:**

- Existing projects keep their plan and data. An account already above its new limit keeps
  its projects and only cannot open another one.
- Signup still creates one free project. The login screen, the "Erişim isteyin" CTA and the
  contact form fields are unchanged.

## Acceptance criteria

- [ ] Free account opens one project, the second gets 409 `project_limit_reached` → `auto:test`
- [ ] Premium account opens up to five owned projects (free ones count), the sixth gets 409 → `auto:test`
- [ ] Enterprise account and the superuser have no limit → `auto:test`
- [ ] A new project of a premium account is premium → `auto:test`
- [ ] List response carries the account plan, count and limit → `auto:test`
- [ ] `set_account_plan` changes every owned project and nothing else → `auto:test`
- [ ] Limit message per plan and the landing cards have no price → `auto:test`
- [ ] A free project accepts a fourth and later services through metrics, evidence, OTLP and deployments → `auto:test`
- [ ] Suites, type check and build pass → `auto:check`
- [ ] Project menu at the limit shows the upgrade dialog for free and the contact dialog for premium → `manual:ui`
- [ ] Landing plans show counts and no price in both languages → `manual:ui`
- [ ] The pencil renames another owned project and keeps the selected one; the demo has none → `manual:ui`
- [ ] Free account owner sees "Premium'a yükseltin" in the top bar, the superuser does not → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/models/workspaces.py` | `PLAN_PROJECT_LIMIT`, plan rank helper |
| `backend/demo/views/workspaces.py` | account plan, limit check, new project plan, `account` block, error code |
| `backend/demo/management/commands/set_account_plan.py` | new command |
| `frontend/src/workspace/*` | types, `projectMessage`, store account data |
| `frontend/src/components/dashboard/ProjectMenu.vue` | usage line and limit dialog |
| `frontend/src/components/public/LandingPage.vue` | plan cards and FAQ copy |

## Resolved questions (approved 2026-12-05)

1. **Account plan rule.** The highest plan among owned projects. No migration.
2. **Existing free projects of a premium account** stay free.
3. **Upgrade link.** The contact form with "Servis izleme" preselected.
