---
slug: workspace-roles-and-audit
title: Workspace roles (owner, admin, operator, viewer), member management and an audit trail
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-11 14:20
updated: 2026-12-11 15:30
---

# Design — Workspace roles, member management and an audit trail

## Approach

- **One permission table.** `sentinel/auth/permissions.py` gets `ACTIONS = {action: roles}`
  and `require(request, action)`. The role comes from `request.membership` (set by
  `resolve_workspace`); the superuser passes every action; a legacy group operator without a
  membership is `operator` in `demo`. Views call `require` instead of the ad-hoc
  `_require_key_manager` / `_require_project_owner`, so the table in the requirements is the
  only place a right is defined. Denial is 403 with `workspace_role_forbidden`.
- **Audit writer.** `sentinel.audit.record(request, action, target, summary)` creates an
  `AuditEntry` inside the caller's `transaction.atomic()`; if the change rolls back, so does
  the entry. `summary` is a dict limited to 2 KB and to allow-listed keys per action (for
  example `{"from": "open", "to": "acknowledged"}`, a key `prefix`, a role change); values
  that look like tokens are refused in tests.
- **Invitations.** `WorkspaceInvitation(workspace, role, token_hash, created_by,
  expires_at, accepted_by, accepted_at, revoked_at)`. The token is generated like ingestion
  keys (random, shown once, SHA-256 stored). Accepting needs a signed-in user, a matching
  unexpired unused token and no existing membership.
- **Owner invariants** in one function used by role change and removal, inside
  `select_for_update` on the project's memberships, so two parallel requests cannot remove
  the last owner.
- **Correlation ID.** Middleware reads `X-Request-ID` if it matches `[A-Za-z0-9-]{8,64}`,
  else creates a UUID4; stores it on the request and a context variable read by a logging
  filter; sets the response header.
- **Retention.** `Workspace.audit_retention_days` (default 365, 90–2555). Celery beat runs
  `purge_expired_audit_entries` daily, per workspace, in batches.
- **Frontend.** The workspace store exposes `can(action)` from the same table (served by
  the current-workspace response as `permissions`, so the client never re-derives it);
  buttons are hidden, not just disabled. Member and audit screens follow
  `frontend/.ai/app.md` and the plain-language rule.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: `AuditEntry` and `WorkspaceInvitation`
  are workspace-owned and deleted with the workspace. Audit entries are kept per the
  project's `audit_retention_days` (default one year). Account events have no workspace, are visible only to the superuser and are kept one year.
- Migration required: yes — two models, one field, two role choices. Generated locally per
  environment, not committed by the agent; recorded in tasks Phase 2.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: JWT as today; the role is read per request from the selected
  project's membership. Audit reads filter by the active workspace (`WorkspaceOwned`).
- Denial behaviour: another project's records are 404 (as today); a role without the
  action gets 403 `workspace_role_forbidden`; export without `enterprise` gets 403
  `plan_feature_unavailable`.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: listed in requirements scope 3.
- Audit and safe logging decision: one writer in the same transaction; allow-listed summary
  keys; no secrets, tokens, passwords or telemetry values; log lines gain the correlation ID.

### Telemetry contract and privacy

- Status: `not_applicable: no telemetry schema or egress change; audit data never leaves the deployment except through an owner's export`

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: invitation acceptance is
  idempotent per token (second use 409); retention task is idempotent and batched;
  fault-injection rights stay superuser-only. Rollback: the new roles are additive; reverting
  the code leaves `admin`/`viewer` rows that the old code treats as unknown, so a rollback
  first maps them to `operator` (documented in tasks).

## Probe findings

- `sentinel/auth/permissions.py:10` — `dashboard_role` is global: any membership means
  `operator`; no per-project check.
- `sentinel/workspaces/resolution.py` — `resolve_workspace` sets `request.membership` for the
  selected project; legacy group operators stay in `demo`.
- `sentinel/views/workspaces.py` — `_require_key_manager` (owner or superuser) guards keys,
  rename and reset; reset and rename refuse `demo`.
- `sentinel/views/incidents.py:120` — status change open to every dashboard user.
- `sentinel/views/faults.py`, `detection.py`, `orders.py` — superuser only.
- Memberships are created only in sign-up, project creation and `assign_demo_workspace`; no
  member endpoints.
- `sentinel/common/middleware.py` — security headers only; no correlation ID.
- `frontend/src/stores/workspace.ts:27–32` — role checks for keys and rename in the client.

## Rejected alternatives

| Option | Why not |
|---|---|
| Django model permissions and groups per workspace | Global per user, not per project; the table is simpler to test |
| Audit via Django signals | Hard to tie to the actor and request; may record changes that the view then rolls back |
| `django-auditlog` or similar | Records field diffs, not product actions; adds a dependency and risks logging secrets |
| Disable instead of hide actions | The user asked for a plain UI; hidden actions avoid confusion, the server enforces anyway |

## API and data contract

- `GET /api/workspaces/v1/current/` adds `permissions: [action, …]` (additive).
- `GET|POST /api/workspaces/v1/members/` — list; `POST` creates an invitation
  `{role}` → `{invitation: {id, role, expires_at}, link}` (link shown once, `no-store`).
- `PATCH|DELETE /api/workspaces/v1/members/<id>/` — change role `{role}` / remove.
- `GET /api/workspaces/v1/invitations/`, `POST …/<id>/revoke/`.
- `POST /api/workspaces/v1/invitations/accept/` `{token}` → the joined project.
- `GET /api/audit/v1/?start&end&action&actor&page&page_size&scope=project|account` — `audit.v1` entries.
- `GET /api/audit/v1/export/?start&end&file_format=csv|jsonl` (not `format`, which DRF reserves) — `enterprise` owners.
- `PATCH /api/workspaces/v1/current/` accepts `audit_retention_days` (owner).
- Audit entry: `id, workspace, actor {id, username} | {principal}, action, target_type,
  target_id, occurred_at, correlation_id, summary`.

## Impact analysis

- Changed: permissions on incident status, keys, rename; new endpoints; middleware; one task.
- Possibly affected: every dashboard view (middleware), the frontend store, runtime smoke.
- Risk: a wrong table entry locks users out or opens writes. Mitigated by one table and a
  per-role test for every state-changing endpoint.
- Recommendation: implement backend table and tests first, then audit, then members, then UI.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-11 | Opened as draft, item 1 of `enterprise-readiness` | Roadmap order approved 2026-12-11 |
| 2026-12-11 | User approved the spec with all five recommendations | Answers to open questions 1-5 |
| 2026-12-11 | Account events need `AuditEntry.workspace` to be nullable; such rows are excluded from every workspace-scoped read and readable only through a superuser path | Answer 3; `WorkspaceOwned` scoping must not leak them |
| 2026-12-11 | Fault and model actions are recorded right after the call succeeds, not inside its transaction: they have side effects outside the database (fault injection, model files) and run their own transactions | A failed call still writes no entry |
| 2026-12-11 | The invitation token is read from the link's fragment by the router and kept in memory only, so the sign-in redirect (`?next=/katil`) never carries it; sign-in and sign-up continue to `/katil` | Frontend rule: no secrets in URLs or storage |
| 2026-12-11 | Export parameter is `file_format`, not `format` | DRF reserves `?format=` for content negotiation |
| 2026-12-11 | The dashboard gets `permissions` and `audit_retention_days` in `GET /api/workspaces/v1/current/`; `canManageProject` split into `canRenameCurrent` and `canResetCurrent` | Admins may rename but not reset |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`, `specs/enterprise-readiness/`
- `sentinel/auth/permissions.py`, `sentinel/workspaces/resolution.py`, `sentinel/views/*.py`,
  `sentinel/models/workspaces.py`, `sentinel/common/middleware.py`, `frontend/src/stores/workspace.ts`
