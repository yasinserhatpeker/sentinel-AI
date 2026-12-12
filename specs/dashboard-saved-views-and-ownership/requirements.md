---
slug: dashboard-saved-views-and-ownership
title: Saved incident views, incident owner and a profile page
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-12 10:30
updated: 2026-12-12 11:00
branches: core-development
---

# Saved incident views, incident owner and a profile page

## Problem

After the dashboard refresh, three things people expect from enterprise tools still need the API:

- Olaylar filters reset on every visit; teams look at the same slices ("payments, critical") daily.
- An incident has no owner, so nobody can tell who is handling it or pick "my incidents".
- The account menu has no page for the person's own name, language and theme; preferences
  live only in the browser.

## Scope

**In:**

- Saved views: a person saves the Olaylar filter (service, severity, status tab) under a name;
  views are listed in the side menu under Olaylar. Personal only, per workspace.
- Incident owner: an incident can have one owner from the workspace; "Bana ata" sets the
  current person, owners can be changed or cleared by anyone allowed to change status; the
  list can filter by owner and by "Bana atananlar".
- Profile page (/profil): display name, language and theme stored on the account and applied
  on sign-in on any browser; read-only email and role.

**Out:** shared team views, view ordering, notification routing by owner, avatars/uploads,
password and SSO changes (stay with the identity provider/settings).

**Existing behaviour preserved:** incident status flow, permissions (viewer cannot assign),
browser-only preferences still work before the profile loads.

## Acceptance criteria

- [x] AC1 — Saved views CRUD under /api/views/v1/ is scoped to the requesting user and workspace;
  another user's view returns 404; name ≤ 48 chars, ≤ 20 views per person → `auto:test`
- [x] AC2 — Saved view filter is validated (known keys only, known severities/tabs) and fails closed → `auto:test`
- [x] AC3 — PUT /api/incidents/v1/<id>/owner/ sets or clears the owner; owner must be a member of
  the incident's workspace; viewers get 403; each change is audited and added to the timeline → `auto:test`
- [x] AC4 — Incident list and detail responses include `owner` (id, display name) and accept
  `owner=me|<id>|none`; schema version bumped where the contract changes → `auto:test`
- [x] AC5 — GET/PATCH /api/me/v1/profile/ reads and updates display name, language and theme only → `auto:test`
- [ ] AC6 — Dashboard: save, open, rename and delete a view from Olaylar; "Bana ata" and owner
  shown on rows and detail; profile page applies language and theme → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| backend models | `SavedView` (user, workspace, name, filter JSON); `Incident.owner` FK (nullable); profile fields on a per-user model |
| backend API | views CRUD, incident owner endpoint, list filter, profile endpoint |
| audit | new actions: `incident.owner_changed`, `account.profile_updated` |
| frontend | side menu views, Olaylar save/owner UI, /profil route, account menu link |

## Decisions (approved 2026-12-12 by Yasin Serhat Peker)

1. Saved views stay personal; no `shared` flag now (team views remain out of scope).
2. When a person leaves the workspace, their incident ownerships are cleared.
3. "Bana ata" on an open incident also moves it to investigating in the same request.
4. One profile per person (`UserProfile`), the same in every workspace.
