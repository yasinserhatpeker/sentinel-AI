---
slug: multi-project-workspaces
title: Several projects per account with a project menu, renaming and project reset
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-05 17:57
updated: 2026-12-05 19:16
branches: feature/multi-project-workspaces
---

# Several projects per account with a project menu, renaming and project reset

## Problem

Since `saas-workspaces-signup` every account owns exactly one workspace. A customer who wants
to monitor a second system, or to start over with different services, has no way to do it:
the only switcher in the top bar is the superuser's "Çalışma alanı" list. The user asked for
a real SaaS behaviour on 2026-12-05: one account, several projects, a project menu, a way to
set a project up again, and project names the user chooses and can change.

## Scope

**In:**

- **Model.** A user can be a member of several workspaces. `WorkspaceMembership.user` becomes
  a foreign key with a unique (user, workspace) pair. The migration is generated outside the
  source tree, as for every model change.
- **Selection.** Members choose a project with the existing `X-Sentinel-Workspace` header.
  The header is honoured only for a workspace the user belongs to; any other slug answers
  404 `workspace_not_found`, so other tenants' slugs cannot be probed. Without a header a
  member gets their first project. The superuser and the demo stay as they are.
- **Role per project.** Owner or operator is read from the membership of the selected
  project, not from the first membership.
- **Project list.** `GET /api/workspaces/v1/` returns the caller's projects (the superuser
  still gets all of them) with name, slug, plan, service usage and role.
- **New project.** `POST /api/workspaces/v1/` with a name creates a free project owned by the
  caller. A user may own at most one free project; the second request answers 409
  `free_project_limit`. Premium and enterprise projects, set by `set_workspace_plan`, are not
  counted. The superuser is not limited.
- **Rename.** `PATCH /api/workspaces/v1/current/` with a name (1–96 characters, trimmed)
  renames the selected project. Owners and the superuser only. The slug never changes, so
  stored selections, keys and links keep working. The demo cannot be renamed.
- **Reset ("Projeyi yeniden kur").** `POST /api/workspaces/v1/current/reset/` revokes every
  active ingestion key of the selected project and clears its service registry, so the plan
  slots can be used by other services. Stored telemetry, incidents and models are kept and
  age out under the retention policy. Owners and the superuser only; not the demo. The
  interface asks for confirmation first.
- **Project menu.** The top-bar switcher becomes a project menu for every user: the button
  shows the project name with "ortam · kullanım" below; the menu lists "Projelerim", then
  "Yeni proje", "Kurulum ve anahtarlar" and, for owners, "Projeyi yeniden kur" and
  "Adını değiştir". A new project opens `/kurulum`. Switching reloads the dashboard as today.
- **Copy.** The interface says "proje" where it said "çalışma alanı". API and code names stay
  `workspace`.

**Out:**

- Deleting projects, inviting other users to a project, transferring ownership, billing.
- Moving telemetry between projects.
- Changing the login screen or the landing access CTA and contact form.

**Existing behaviour preserved:** Signup still creates the first project. The superuser lands
on the demo and sees every project. Group operators without a membership stay in the demo.
Ingestion keys keep authenticating to the workspace they were issued for. Fault experiments
stay demo-only.

## Acceptance criteria

- [x] A user with two memberships reads each project's data only when that project is
  selected; a slug of a project they do not belong to answers 404 → `auto:test`
- [x] Without a header a member gets their first project; the superuser still lands on the
  demo → `auto:test`
- [x] The role used for key management comes from the selected project's membership →
  `auto:test`
- [x] The project list returns only the caller's projects, and every project for the
  superuser → `auto:test`
- [x] Creating a project makes the caller its owner; a second free project answers 409
  `free_project_limit`; a premium project does not count → `auto:test`
- [x] Owners can rename the selected project, operators and the demo cannot, and the slug
  does not change → `auto:test`
- [x] Reset revokes active keys and clears the service registry, keeps telemetry and
  incidents, is refused for operators and the demo, and is safe to repeat → `auto:test`
- [x] `assign_demo_workspace` and signup work with several memberships per user →
  `auto:test`
- [x] Backend suite, frontend tests, `vue-tsc` and build pass; `makemigrations --check
  --dry-run` lists only the planned membership change → `auto:check`
- [ ] The project menu switches projects, creates a project and opens Kurulum, renames, and
  resets after confirmation; the superuser still sees the demo first → `manual:ui`
- [x] On the live stack the existing accounts keep their project and data after the
  migration → `manual:api`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/models/workspaces.py` | Membership foreign key and unique pair |
| `backend/demo/workspaces.py` | Header-based selection for members, membership of the selected project |
| `backend/demo/views/workspaces.py` | Project list for members, create, rename, reset |
| `backend/demo/urls.py` | `workspaces/v1/` POST, `workspaces/v1/current/` PATCH, `workspaces/v1/current/reset/` |
| `backend/demo/auth_views.py`, `management/commands/assign_demo_workspace.py` | Several memberships per user |
| `backend/demo/tests/test_workspaces.py` | Selection, list, create, limit, rename, reset |
| `frontend/src/components/dashboard/ProjectMenu.vue` (new), `TopBar.vue` | Project menu |
| `frontend/src/stores/workspace.ts`, `workspace/service.ts`, `workspace/types.ts` | List for members, create, rename, reset |
| `frontend/src/views/SetupView.vue`, signup copy | "Proje" wording |

## Resolved questions

Approved by the user on 2026-12-05.

1. One free project per account. More projects come with premium.
2. A reset clears the environment default together with the service registry.
3. The selection is not remembered across sign-ins; it lives in the tab session.
