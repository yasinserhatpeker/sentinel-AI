---
slug: dashboard-saved-views-and-ownership
title: Saved incident views, incident owner and a profile page
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-12 10:30
updated: 2026-12-12 11:00
---

# Tasks — Saved incident views, incident owner and a profile page

## Phase 0 — Probe and gates

- [x] Answer the open questions in requirements.md.
- [x] Confirm every gate in design.md.
- [x] Record backend and frontend test baselines (after the change: backend 433 tests, 14 of them new; frontend 210, 2 new; all passing. No separate run before the change).

## Phase 1 — Implement

- [x] Models and serializers (no migration files committed).
- [x] Views CRUD API and tests (AC1, AC2).
- [x] Incident owner API, filter, audit and timeline (AC3, AC4).
- [x] Profile API (AC5).
- [x] Dashboard: saved views in the side menu, owner on rows/detail, Bana ata, /profil (AC6).

## Phase 2 — Verification record

| AC | Method | Result |
|---|---|---|
| AC1–AC5 | `auto:test` | pass 2026-12-12: `python manage.py test sentinel --settings=config.test_settings` → 433 tests OK, incl. `tests/workspaces/test_people.py` (14) |
| AC6 | `manual:ui` | pending: the running api container has the old code, so the new endpoints answer 404. Checked only that Olaylar, the side menu and /profil degrade cleanly. Needs the api rebuilt with a generated migration, then a check of save/open/rename/delete view, Bana ata and the profile page |
