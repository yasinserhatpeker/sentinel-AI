---
slug: dashboard-saved-views-and-ownership
title: Saved incident views, incident owner and a profile page
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-12 10:30
updated: 2026-12-12 11:00
---

# Design — Saved incident views, incident owner and a profile page

## Approach

- `SavedView(id, user, workspace, name, filter JSON, created_at, updated_at)`; filter is a
  versioned object `{"v": 1, "service", "severity", "tab", "owner"}` validated by a serializer
  with an allow-list.
- `Incident.owner` nullable FK to the user, `on_delete=SET_NULL`; removing a membership clears
  owners in that workspace in the same transaction.
- `UserProfile(user 1:1, display_name, language, theme)`; the session response carries it so
  the dashboard applies it at sign-in.
- Frontend: `useIncidentsStore` gains `owner` filter; views store; /profil route.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope: views are per user and workspace; owner is workspace data; profile is per user.
  Views and profile are deleted with the user; no telemetry is stored.
- Migration required: yes — three model changes. Agents do not write migration files; local
  Docker generates them.

### Authentication and query visibility

- Status: `confirmed`
- Every query filters by the requesting user and the active workspace; owner candidates are
  workspace members only.
- Denial: other people's views → 404; viewer assigning → 403; unknown owner → 400.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: view create/update/delete, owner set/clear, profile update.
- `incident.owner_changed` (from/to user ids) and `account.profile_updated` (changed field names)
  go to the audit log; view names and profile values are not logged. Saved views are not audited:
  they are personal and change nothing others see.

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry schema or LLM context changes`

### Operational safety

- Status: `confirmed`
- Owner PUT is idempotent; rollback drops the new fields with no effect on existing incidents.

## Probe findings

- `backend/sentinel/models/incidents.py` — `Incident` has no owner; timeline has `actor` as a string.
- `backend/sentinel/models/workspaces.py` — `WorkspaceMembership` holds role per workspace.
- `backend/sentinel/urls.py` — `incidents/v1/<id>/status/` is the pattern to follow for owner.
- `frontend/src/incidents/list-tools.ts` — filter shape the saved view stores.
