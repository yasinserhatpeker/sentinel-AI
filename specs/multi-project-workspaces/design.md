---
slug: multi-project-workspaces
title: Several projects per account with a project menu, renaming and project reset
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-05 17:57
updated: 2026-12-05 19:19
---

# Design — Several projects per account with a project menu, renaming and project reset

## Approach

1. **Membership.** `WorkspaceMembership.user` becomes `ForeignKey(related_name="workspace_memberships")`
   with `UniqueConstraint(user, workspace)`. Existing rows stay valid; the generated
   migration is an `AlterField` plus `AddConstraint` in the `local_migrations` volume.
2. **Selection.** `memberships_for(user)` returns the user's memberships ordered by
   `created_at`. `resolve_workspace` reads the header for members too: a slug among their
   memberships selects it, any other slug raises `WorkspaceNotFound`, no header gives the
   first membership. `request.membership` carries the selected membership; `_role` reads it.
3. **List and create.** `WorkspaceListView` moves from `IsSuperUser` to `IsDashboardUser`.
   Members get their memberships with role; the superuser gets every workspace with role
   `superuser`. `POST` validates the name, counts free workspaces where the caller is owner
   inside a transaction with `select_for_update` on the user's membership rows, creates the
   workspace with `_unique_workspace_slug` and an owner membership, and returns it (201).
4. **Rename.** `CurrentWorkspaceView.patch` validates the name and saves `name` only.
5. **Reset.** `CurrentWorkspaceResetView.post` revokes active keys and deletes the
   workspace's `WorkspaceService` rows in one transaction, then logs the slug, the number of
   revoked keys and services, and the user ID. It returns the fresh usage.
6. **Interface.** `ProjectMenu.vue` replaces the superuser `SelectMenu` and the plain name.
   It uses the store's `available` list for everyone. "Yeni proje" and "Adını değiştir"
   open a small in-page dialog with one name field; "Projeyi yeniden kur" opens a
   confirmation dialog naming what is revoked and what is kept. After create the store
   selects the new slug and opens `/kurulum`; after rename and reset it refreshes.
7. **Store.** `select` works for every user. The selected slug stays in `sessionStorage`
   (`sentinel-workspace`), and `workspaceHeaders()` already sends it.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: No new data. Reset deletes registry rows
  only; telemetry, incidents and models remain and follow the existing retention policy.
- Migration required: yes, generated outside the source tree: membership `user` becomes a
  foreign key with a unique (user, workspace) constraint. No data change.

### Authentication and query visibility

- Status: `confirmed`
- Every dashboard query stays scoped by the resolved workspace. Members can select only
  their own projects; an unknown or foreign slug answers 404 with no difference between the
  two. The superuser keeps full visibility. Ingestion keys are unchanged.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: create, rename and reset. Create needs an authenticated dashboard
  user; rename and reset need the owner role of the selected project or the superuser.
- Audit and safe logging decision: each path logs the workspace slug, the action and the
  user ID. Names, tokens and emails are not logged.

### Telemetry contract and privacy

- Status: `not_applicable: ingestion and the telemetry schema are unchanged`

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: reset is idempotent; create is
  limited per user under a row lock; rename is a single update. Rollback is a code revert
  plus the reverse migration; one membership per user still satisfies the old constraint
  unless a user created a second project. Fault injection stays demo-only.

## Probe findings

- `backend/demo/models/workspaces.py` — membership is `OneToOneField` with the comment
  "One workspace per user in v1".
- `backend/demo/workspaces.py` — members always get their single membership and the header is
  ignored for them.
- `backend/demo/views/workspaces.py` — `WorkspaceListView` is superuser-only; `_role` reads
  the first membership.
- `backend/demo/management/commands/assign_demo_workspace.py` — `get_or_create(user=...)`
  would fail with several memberships; it must look up (user, demo).
- `frontend/src/components/dashboard/TopBar.vue` — superuser `SelectMenu`, otherwise the
  project name as plain text.

## Rejected alternatives

| Option | Why not |
|---|---|
| Keep one project and add only a reset | The user chose real multi-project behaviour on 2026-12-05 |
| Put the project slug in the URL path | Touches every route and stored link before the presentation; the header already exists |
| Rename by changing the slug too | Breaks stored selections and links for no user benefit |
| Delete the project's telemetry on reset | Destructive and slow; retention already removes it |

## API and data contract

- `GET /api/workspaces/v1/` → `workspaces.v2`: `results[]` with `slug`, `name`, `plan`,
  `service_limit`, `service_count`, `role`.
- `POST /api/workspaces/v1/` `{name}` → 201 `workspace.v1` of the new project; 409
  `free_project_limit`; 400 `workspace_name_invalid`.
- `PATCH /api/workspaces/v1/current/` `{name}` → 200 `workspace.v1`; 403
  `workspace_owner_required`; 403 `demo_workspace_readonly`.
- `POST /api/workspaces/v1/current/reset/` → 200 `workspace.v1` with `revoked_keys` and
  `cleared_services`; same 403 codes.
- Compatibility: `workspace.v1` is unchanged; the list moves to `workspaces.v2` because it
  gains `role` and members can read it.

## Impact analysis

- Changed: membership model, workspace resolution, workspace views, top bar.
- Possibly affected: every dashboard view through `resolve_workspace` (covered by the
  existing scoping tests), signup, the demo backfill command.
- Risk: the migration runs on the live stack before Thursday. A database dump is taken first.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-05 | Several projects per account | User decision |
| 2026-12-05 | Users name projects at creation and can rename them; the slug stays fixed | User request |
| 2026-12-05 | One free project per account; premium projects are not counted | User approval of open question 1 |
| 2026-12-05 | Reset also clears the environment default | User approval of open question 2 |
| 2026-12-05 | The selection lives in the tab session only | User approval of open question 3 |
| 2026-12-05 | The rename dialog opens with the current name selected | Found in the manual check: renaming usually replaces the whole name |
| 2026-12-05 | `ConfirmDialog` gets `margin: auto` | The global reset removed the native dialog's centring, so every confirmation (also key revocation on Kurulum) opened in the top-left corner |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`, `backend/.ai/testing.md`
- `specs/saas-workspaces-signup/design.md`
