---
slug: dashboard-saved-views-and-ownership
title: Saved incident views, incident owner and a profile page
author: Yasin Serhat Peker
area: backend
status: draft
verification: full
created: 2026-12-12 10:30
updated: 2026-12-12 10:30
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

- [ ] AC1 — Saved views CRUD under /api/views/v1/ is scoped to the requesting user and workspace;
  another user's view returns 404; name ≤ 48 chars, ≤ 20 views per person → `auto:test`
- [ ] AC2 — Saved view filter is validated (known keys only, known severities/tabs) and fails closed → `auto:test`
- [ ] AC3 — PUT /api/incidents/v1/<id>/owner/ sets or clears the owner; owner must be a member of
  the incident's workspace; viewers get 403; each change is audited and added to the timeline → `auto:test`
- [ ] AC4 — Incident list and detail responses include `owner` (id, display name) and accept
  `owner=me|<id>|none`; schema version bumped where the contract changes → `auto:test`
- [ ] AC5 — GET/PATCH /api/me/v1/profile/ reads and updates display name, language and theme only → `auto:test`
- [ ] AC6 — Dashboard: save, open, rename and delete a view from Olaylar; "Bana ata" and owner
  shown on rows and detail; profile page applies language and theme → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| backend models | `SavedView` (user, workspace, name, filter JSON); `Incident.owner` FK (nullable); profile fields on a per-user model |
| backend API | views CRUD, incident owner endpoint, list filter, profile endpoint |
| audit | new actions: `incident.owner_changed`, `profile.updated` |
| frontend | side menu views, Olaylar save/owner UI, /profil route, account menu link |

## Open questions

1. Should a saved view also be shareable with the team later (affects the model now: `shared` flag)?
2. When an owner leaves the workspace, clear the owner (proposed) or keep the name?
3. Should "Bana ata" also move an open incident to investigating (proposed: yes, one step)?
4. Profile fields on a new `UserProfile` model (proposed) or on `WorkspaceMembership` (per workspace)?
