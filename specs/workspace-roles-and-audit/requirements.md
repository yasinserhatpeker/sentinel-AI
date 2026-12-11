---
slug: workspace-roles-and-audit
title: Workspace roles (owner, admin, operator, viewer), member management and an audit trail
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-11 14:20
updated: 2026-12-11 14:40
branches: feature/workspace-roles-and-audit → core-development
---

# Workspace roles, member management and an audit trail

Item 1 of `enterprise-readiness`. Shared rules (scope, audit writer, secrets, compatibility)
come from that roadmap.

## Problem

- **Two roles only.** A membership is `owner` or `operator`. Every member can change incident
  status; there is no read-only access for managers, auditors or support staff.
- **No member management.** Members are created only at sign-up, at project creation (the
  creator becomes owner) and by the `assign_demo_workspace` command. An owner cannot add a
  colleague, change a role or remove someone.
- **No audit trail.** State changes are logged as text lines (`workspace_renamed`,
  `ingestion_key_created` …) and incident changes as timeline events. Nothing answers "who
  changed what, when" for a workspace, and logs are not kept or exportable.
- **No request correlation ID.** Log lines and records cannot be tied to one request.

## Scope

**In:**

1. **Roles** `owner`, `admin`, `operator`, `viewer` per workspace membership, with one
   permission table enforced on the server:

   | Action | owner | admin | operator | viewer |
   |---|:-:|:-:|:-:|:-:|
   | Read dashboards, incidents, findings | ✓ | ✓ | ✓ | ✓ |
   | Change incident status | ✓ | ✓ | ✓ | – |
   | Create / revoke ingestion keys | ✓ | ✓ | – | – |
   | Invite, change role, remove members | ✓ | ✓¹ | – | – |
   | Rename project | ✓ | ✓ | – | – |
   | Reset project (revoke all keys, clear services) | ✓ | – | – | – |
   | Read the audit trail | ✓ | ✓ | – | – |
   | Export the audit trail (`enterprise` plan) | ✓ | – | – | – |
   | Set audit retention | ✓ | – | – | – |

   ¹ An admin cannot grant or remove `owner`, and cannot change their own role. A project
   always keeps at least one owner. The superuser keeps full access; superuser-only actions
   (fault experiments, model training and activation, demo orders) are unchanged.

2. **Member management** API and screen: list members; invite by a one-time link (token
   shown once, stored hashed, expires in 7 days, single use, bound to a role); change a role;
   remove a member. A removed member loses access at the next request (the membership check
   runs on every request) and at the latest when the access token expires (10 minutes).
3. **Audit trail.** One writer, called in the same transaction as the change, records
   `actor`, `action`, `target_type`, `target_id`, `workspace`, `occurred_at`,
   `correlation_id` and a bounded `summary` without secrets, tokens or telemetry values.
   Covered actions: incident status change, analysis request, ingestion key create and
   revoke, project create, rename and reset, member invite, join, role change and removal,
   audit retention change, fault experiment start, stop and repeat, model training and
   activation. Sign-in, sign-out and failed sign-in are account events (see open question 3).
4. **Audit reading and export.** Owners and admins read their own project's trail, newest
   first, filtered by time, action and actor, paged. Owners on the `enterprise` plan export
   it as CSV or JSON Lines for a time range.
5. **Retention.** One year by default, set per project (90 days – 7 years); a daily task
   deletes older entries.
6. **Correlation ID** middleware: accepts a safe incoming `X-Request-ID` or creates one,
   returns it in the response, and puts it on log lines and audit entries.
7. **Dashboard** hides actions the role cannot take (the server still enforces them); a
   member screen and an audit screen in plain language.

**Out:** SSO (item 3), notifications (item 2), sending invitation e-mails (the link is
copied by the inviter until notifications exist), billing, changes to superuser-only
screens.

**Existing behaviour preserved:**

- Existing `owner` and `operator` memberships keep their rights; the default role for new
  memberships stays `operator` except the project creator (`owner`).
- Group operators without a membership (the legacy demo path) keep operator rights in `demo`.
- The `demo` project stays non-renamable and non-resettable.
- API fields stay; `role` may now also be `admin` or `viewer`. New endpoints are additive.

## Acceptance criteria

- [ ] Every state-changing endpoint has a test per role proving the permission table, and a
      `viewer` gets 403 on each → `auto:test`
- [ ] Owner invariants: an admin cannot grant/remove `owner` or change their own role; the
      last owner cannot be removed or demoted → `auto:test`
- [ ] Invitation tokens are stored hashed, single use, expire after 7 days and cannot be
      used for another project → `auto:test`
- [ ] Each covered action writes exactly one audit entry in the same transaction; a failed
      change writes none; summaries contain no token, key, password or telemetry value →
      `auto:test`
- [ ] Audit reading is limited to the project's owners and admins; another project's entries
      are not found; export needs `enterprise` and owner → `auto:test`
- [ ] Retention task deletes only entries older than each project's setting → `auto:test`
- [ ] Responses carry `X-Request-ID`; an unsafe incoming value is replaced → `auto:test`
- [ ] Dashboard hides status buttons for viewers and key/member actions for operators; the
      member and audit screens work in Turkish and English → `auto:test` + `manual:ui`
- [ ] Backend and frontend suites and CI pass → `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/sentinel/models/workspaces.py` | Roles `admin`, `viewer`; `WorkspaceInvitation`; `audit_retention_days` on `Workspace` |
| `backend/sentinel/models/` new `audit.py` | `AuditEntry` (workspace-owned) |
| `backend/sentinel/audit/` (new) | `record()` writer, summary bounding, export |
| `backend/sentinel/auth/permissions.py` | `workspace_role()` and `require(request, action)` from one permission table |
| `backend/sentinel/views/workspaces.py`, `incidents.py`, `faults.py`, `detection.py`, `auth.py` | Permission checks via the table; audit calls |
| `backend/sentinel/views/` new `members.py`, `audit.py` | Member and audit endpoints |
| `backend/sentinel/common/middleware.py` | Correlation ID |
| `backend/sentinel/tasks.py`, `config/settings.py` | Daily audit retention task |
| `frontend/src/stores/workspace.ts` and views | Role-aware actions, member screen, audit screen |
| Migrations | Needed (new models, fields, role values); generated locally, not by agents |

## Open questions

None. Resolved 2026-12-11 by the user, who accepted every recommendation:

1. **Invitation without e-mail.** The inviter copies a one-time link shown once; e-mail
   delivery comes with the notifications item.
2. **Who may invite whom.** Owners invite any role; admins invite `admin`, `operator` or
   `viewer`.
3. **Account events.** Sign-in, sign-out and failed sign-in are stored with no workspace,
   visible only to the superuser, kept one year; a failed sign-in stores the attempted
   username hashed, never the password.
4. **Existing log lines.** Kept, with the correlation ID added; the audit trail is the record
   of truth.
5. **Plan gating.** Reading the trail on every plan; export on `enterprise` only.
