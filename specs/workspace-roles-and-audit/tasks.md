---
slug: workspace-roles-and-audit
title: Workspace roles (owner, admin, operator, viewer), member management and an audit trail
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-11 14:20
updated: 2026-12-11 15:30
---

# Tasks — Workspace roles, member management and an audit trail

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines (backend 330 OK, frontend 158 OK before the change, 2026-12-11).
- [x] Read the frontend rules before the UI work (`frontend/.ai/app.md` does not exist; `README.md`, `project-conventions.md` and `frontend-ai-rules.md` read).

## Phase 1 — Implement

- [x] Correlation ID middleware and logging filter; tests.
- [x] Roles `admin`, `viewer`; permission table and `require`; replace ad-hoc checks; per-role tests for every state-changing endpoint.
- [x] `AuditEntry` and `record()`; calls in every covered action; same-transaction and no-secret tests.
- [x] Invitations, member list, role change, removal, owner invariants; tests.
- [x] Audit read and `enterprise` export; retention field and daily task; tests.
- [x] Frontend: `permissions` in the store, hidden actions, Team (`/ekip`), Change history (`/gecmis`) and join (`/katil`) pages (tr/en); tests.
- [ ] Browser check of the three pages and the hidden actions per role, after the holdout ends and local migrations are generated.
- [x] Docs: roles and audit in `docs/guides/operator-access.md`; rollback note (map `admin`/`viewer` to `operator`).

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Per-role test for every state-changing endpoint; viewer 403 | `auto:test` | `sentinel.tests.workspaces.test_roles_and_audit.PermissionTableTests`, 2026-12-11 |
| Owner invariants | `auto:test` | `MemberTests` (admin limits, last owner), 2026-12-11 |
| Invitation tokens hashed, single use, 7 days, own project | `auto:test` | `MemberTests` (hashed, accepted/expired/revoked/unknown), 2026-12-11 |
| One audit entry per action, none on failure, no secrets | `auto:test` | `AuditTrailTests`, 2026-12-11 |
| Audit read scope; export owner + enterprise | `auto:test` | `AuditTrailTests` + `PermissionTableTests.test_another_projects_records_stay_not_found`, 2026-12-11 |
| Retention per project | `auto:test` | `AuditTrailTests.test_retention_deletes_only_older_entries_per_project`, 2026-12-11 |
| `X-Request-ID` | `auto:test` | `sentinel.tests.platform.test_request_id`, 2026-12-11 |
| Dashboard hides actions; pages in tr/en | `auto:test` + `manual:ui` | `tests/workspace/team.test.ts`, `tests/router/invitation-link.test.ts`; `npx vitest run` 166 OK, `vue-tsc` clean, 2026-12-11. Browser check pending |
| Suites | `auto:check` | `manage.py test sentinel --settings=config.test_settings` 353 OK, 2026-12-11; CI pending |

- [ ] Record every automatic command result.
- [ ] Record the local migration generation (not committed by the agent).
- [ ] Confirm the commit trailer uses `Spec: workspace-roles-and-audit`.
