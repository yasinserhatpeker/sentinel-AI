---
slug: plan-project-limits
title: Plans differ by project count only, an upgrade path at the limit and plan cards without prices
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-05 20:26
updated: 2026-12-05 20:37
---

# Design — Plans differ by project count only, an upgrade path at the limit and plan cards without prices

## Approach

1. **Constants.** `PLAN_PROJECT_LIMIT = {"free": 1, "premium": 5, "enterprise": None}` and
   `PLAN_RANK = {"free": 0, "premium": 1, "enterprise": 2}` next to `PLAN_SERVICE_LIMIT`.
2. **Account plan.** `account_plan(owned_memberships)` returns the highest ranked plan, or
   `free` with no projects. `account_summary(user)` returns plan, owned count and limit.
3. **Create.** `WorkspaceListView.post` keeps `select_for_update` on the owner's
   memberships, computes the account plan from them, refuses with
   `ProjectLimitReached` (409 `project_limit_reached`; the exception handler keeps only
   the code, so plan and limit come from the list response) when the owned count reaches the limit, and creates the project with the account plan.
4. **List.** Adds `account` for members; the superuser gets `{plan: "enterprise",
   project_limit: null}`.
5. **Command.** `set_account_plan` validates the plan, updates the owned workspaces in one
   transaction and prints the number of projects changed. Emails are not logged.
6. **Interface.** The store keeps `account`. `ProjectMenu.vue` shows "n / limit proje" under
   "Yeni proje", and at the limit opens a `ConfirmDialog` whose confirm action follows the
   upgrade or contact link. `projectMessage("project_limit_reached", plan)` gives the text.
7. **Top bar.** `TopBar.vue` shows a primary "Premium'a yükseltin" link when the store's
   `canUpgrade` is true (account plan free, at least one owned project, not superuser). On
   narrow screens it keeps only the arrow icon.
8. **No service limit.** `PLAN_SERVICE_LIMIT`, `Workspace.service_limit`,
   `ServiceLimitReached` and `_limit_response` are removed. `register_services` keeps the
   workspace row lock and records new pairs only. `_usage` and `_summary` return
   `service_limit: null`. The frontend drops `usageShare`, `atLimit`, the meter and the
   banner, and `usageLabel` reads "5 servis".
9. **Landing.** The plan objects lose `price` and `period`; the template drops both lines
   and keeps the tagline. Feature lists start with the project and service limits.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- No new data and no migration. Plans stay on workspaces.

### Authentication and query visibility

- Status: `confirmed`
- Unchanged. The account summary counts only the caller's own owner memberships.

### Mutation, audit and logging

- Status: `confirmed`
- Create keeps its log line. The command logs the plan and the number of projects, never
  the email.

### Telemetry contract and privacy

- Status: `not_applicable: ingestion is unchanged`

### Operational safety

- Status: `confirmed`
- The limit check stays inside the locked transaction. Rollback is a code revert; plans set
  by the command remain valid for the old code.

## Probe findings

- `backend/demo/views/workspaces.py:156–174` — create counts free owned projects only and
  always creates a free project.
- `backend/demo/models/workspaces.py:11–24` — plans free, premium, enterprise with service
  limits 3, 25, unlimited.
- `frontend/src/components/public/LandingPage.vue:40–43, 88–91, 299–300` — plan cards with
  `price` ("0 ₺", "$0") and `period`.
- `frontend/src/workspace/plan.ts:23–28` — `free_project_limit` message points to the team.

## Decision log

- 2026-12-05 — Open questions resolved: highest owned plan, old free projects stay free,
  upgrade through the contact form. The user added a top bar upgrade button.
- 2026-12-05 — The superuser's new projects start free so its test projects behave like
  customer ones. The superuser has no project limit.
- 2026-12-05 — The user removed the service limit from every plan: plans differ only by
  project count, enterprise is priced by the team per project count. The service
  registry stays for the usage list and the project reset.
