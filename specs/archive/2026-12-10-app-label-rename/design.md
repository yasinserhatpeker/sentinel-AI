---
slug: app-label-rename
title: Rename the Django app from demo to sentinel, tables and history included
author: Yasin Serhat Peker
area: platform
status: done
created: 2026-12-10 17:41
updated: 2026-12-10 18:40
---

# Design — Rename the Django app from demo to sentinel, tables and history included

## Approach

Django cannot detect an app rename: with a new label, `makemigrations` would create
empty `sentinel_*` tables and leave the data in `demo_*`. So the rename is two parts that
must land together:

1. **Code:** `git mv backend/demo backend/sentinel`, then the same import, string and
   `mock.patch` rewrite as in `repository-layout-cleanup`, with `demo.` → `sentinel.`.
   `AppConfig`: `SentinelConfig`, `name = "sentinel"`, default label `sentinel`.
2. **Database:** a one-time, idempotent transition that makes an existing `demo`
   database look exactly as if it had always been `sentinel`. After it, the regenerated
   migration history is marked applied with `--fake-initial`.

No migration file is committed. Each environment still generates its own migrations, as
`entrypoint.sh` does today.

### Transition command `rename_demo_app`

Runs in one database transaction. Every step checks state first, so a second run is a
no-op and a fresh database (no `demo_*` tables) is a no-op.

1. Refuse to run when both `demo_*` and `sentinel_*` tables exist (half-done or
   conflicting state); print what was found and exit non-zero.
2. `ALTER TABLE demo_<model> RENAME TO sentinel_<model>` for the 20 model tables (names
   from the model registry, not from a pattern match).
3. Rename the 18 `Meta.indexes` indexes: for each model index without an explicit
   name, find the database index on the same columns and rename it to the name Django
   computes for the new table (`model._meta.indexes[i].name`). Named `UniqueConstraint`s
   do not contain the table name and stay as they are.
4. Rename sequences owned by auto-increment key columns (`demo_<model>_id_seq` →
   `sentinel_<model>_id_seq`).
5. `UPDATE django_content_type SET app_label = 'sentinel' WHERE app_label = 'demo'`.
   Permissions keep their content-type ids, so the 80 `demo` permissions follow; no
   group uses them today.
6. `UPDATE django_migrations SET app = 'demo_archived' WHERE app = 'demo'` (kept so
   `--reverse` can restore the old history; an earlier `demo_archived` set is replaced).

`--dry-run` prints every statement and changes nothing. `--reverse` runs the inverse
statements, recomputing the old index names with Django's own naming function for the
`demo_` table names. The command logs only counts and object names, never row data.

### `entrypoint.sh` flow (`migrate-and-run`)

1. Existing Python preamble copies the source into `/app-local`.
2. New: if `/app-local/demo/migrations/0*.py` exist and `/app-local/sentinel/migrations`
   has none, move the old folder to `/app-local/_archive/demo-migrations-<UTC time>/`
   (kept, not deleted, for rollback).
3. Removed: the step that copies tracked baseline migrations, because source no longer
   holds any.
4. `python manage.py check`
5. New: `python manage.py rename_demo_app`
6. `python manage.py makemigrations sentinel --noinput`
7. `python manage.py migrate --fake-initial --noinput`. On a renamed database the new
   `0001_initial` is faked because all tables and columns exist; on a fresh database it
   runs normally.
8. Unchanged: `ensure_local_additive_schema`, `assign_demo_workspace`, `runserver`.

The test-container branch of `entrypoint.sh` changes `makemigrations demo` to
`makemigrations sentinel`.

### Celery and the switch moment

Task names become `sentinel.tasks.*` and `CELERY_BEAT_SCHEDULE` follows. `worker` and
`beat` must not query tables while `api` runs the transition. Switch procedure:

1. `pg_dump` backup.
2. Stop `beat`, let `worker` finish its queue, stop `worker`.
3. Rebuild and start `api`; it runs the transition.
4. Rebuild and start `worker` and `beat`.

A message queued under an old `demo.tasks.*` name would be rejected once as an
unregistered task (open question 4).

### Rehearsal before the real switch

1. `pg_dump -Fc` of the local database to the agreed backup folder.
2. Restore it into a scratch database `sentinel_rehearsal` in the same Postgres
   container; this also proves the backup restores.
3. Copy the current `/app-local/demo/migrations` into a scratch directory.
4. Run the new image against `sentinel_rehearsal` with that scratch migration directory
   (disposable container, no ports, the live database untouched): transition,
   `makemigrations sentinel`, `migrate --fake-initial`.
5. Checks: `makemigrations --check --dry-run` no changes, `migrate --plan` empty, row
   counts per table equal to the dump, introspected schema equal to the model state, no
   `demo` table, content type or migration row left. Then `--reverse` and check that the
   `demo` state is back.
6. Drop `sentinel_rehearsal`.

### Old → new paths

| Old | New |
|---|---|
| `backend/demo/` | `backend/sentinel/` |
| `demo.apps.DemoConfig` | `sentinel.apps.SentinelConfig` |
| `demo.<module>` imports and strings | `sentinel.<module>` |
| `demo.tasks.<task>` | `sentinel.tasks.<task>` |
| `python manage.py test demo` | `python manage.py test sentinel` |
| tables `demo_<model>` | `sentinel_<model>` |
| `Meta.indexes` names `demo_<…>_idx` | `sentinel_<…>_idx` (Django-computed) |
| `/app-local/demo/migrations/` | archived; `/app-local/sentinel/migrations/` regenerated |

`demo-services/`, the meter `sentinel.demo.queue`, the `assign_demo_workspace` command
and the demo workspace slug keep their names: they are about the demo, not the app.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: no row is created, changed or deleted
  in any model table. Only table, index and sequence names change, plus the
  `django_content_type` app label and the app name of the `demo` rows of
  `django_migrations`. Retention
  rules are unchanged.
- Migration required: yes, per environment and never committed (user decision,
  2026-12-10: no migration file in the repository). The `sentinel` history is regenerated
  and faked on databases that went through the transition; fresh databases migrate
  normally. The three tracked baseline files are removed and `.gitignore` blocks new ones.
- Confirmed by the user on 2026-12-10 with the spec approval.

### Authentication and query visibility

- Status: `not_applicable: permission classes, authentication backends, workspace scoping and every query stay the same; only module paths change`
- Access mode and scope: unchanged.
- Denial behaviour: unchanged; covered by the existing denial tests.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: the transition command changes schema objects and two Django
  bookkeeping tables, in one transaction, idempotently.
- Audit and safe logging decision: the command prints the statements it runs and the
  counts; no row data. `assign_demo_workspace` and the API audit paths are unchanged.
  Confirmed by the user on 2026-12-10.

### Telemetry contract and privacy

- Status: `not_applicable: no schema, attribute, redaction or egress change`
- Schema/version and cardinality controls: unchanged.
- Redaction and external-egress decision: unchanged.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: the command is idempotent
  and refuses mixed states. Rollback paths: `rename_demo_app --reverse` plus the
  archived migrations and the previous image, or a restore of the `pg_dump` backup. The
  switch stops `beat` and `worker` before `api` transitions. Fault-injection code is
  untouched.
- Confirmed by the user on 2026-12-10: backup in `~/Backups/sentinel-ai/`, rename before
  items 8 and 9, and the switch only in a window with no running holdout or fault
  experiment.

## Probe findings

- `backend/demo/models/` — 20 concrete models, 18 unnamed `Meta.indexes` (names derived
  from the table name), all `UniqueConstraint`s named without the table name, no
  explicit `db_table`, primary keys mostly UUID; the rest use the default
  `BigAutoField` with a sequence.
- Model dependencies have no cycle (workspaces ← telemetry ← detection ← incidents;
  workspaces ← experiments; orders standalone), which keeps a later split (C2) open.
- Live local database (read-only queries, 2026-12-10): 20 `demo_*` tables, 20 `demo`
  content types, 11 `demo` rows in `django_migrations`, 80 `demo` permissions, 0 group
  permissions on them, database size about 2.9 GB.
- `/app-local/demo/migrations/` holds `0001`–`0011` generated locally; source tracks
  only `0001`–`0003`.
- `backend/entrypoint.sh` — hard-codes `demo/migrations` in the copy step and
  `makemigrations demo` in two places.
- `backend/config/test_settings.py` — `MIGRATION_MODULES = {"demo": None}` and the
  instrumentation stub path.
- `backend/config/settings.py` — `demo.apps.DemoConfig`, three dotted paths, five beat
  task names; `config/urls.py` includes `demo.urls`.
- `.github/workflows/ci.yml` — `python manage.py test demo`.
- No code uses Django model permissions or content types directly.

## Rejected alternatives

| Option | Why not |
|---|---|
| Rename only the package, keep label `demo` (option B) | Leaves `demo` in tables, history and admin; the user chose a full cleanup |
| Keep `db_table = "demo_…"` on every model under the new label | Hides the old name in every model and keeps the confusion in the database |
| Hand-written `SeparateDatabaseAndState` migration | Would be a committed migration file; the history is generated per environment |
| Let `makemigrations` create new tables and copy data | Copies ~2.9 GB, needs downtime and a data migration; renaming is metadata-only |
| Split into several apps in the same change (C2) | Stacks two risky transitions; the same command pattern can do it later |

## API and data contract

- Endpoint(s): unchanged.
- Event/schema fields: unchanged.
- Query parameters and response shape: unchanged.
- Compatibility: Python import paths, Celery task names, the CI test label and database
  object names change. Open branches that touch `backend/demo/` must rebase.

## Impact analysis

- Changed: package path, app label, database object names, migration history, Celery
  task names, entrypoint, CI test label, docs.
- Possibly affected: local scripts or notes that use `demo.*` paths, any message queued
  under an old task name, approved follow-ups (items 8 and 9) that have not started.
- Risk: medium-high for the local database (mitigated by backup, rehearsal, a reversible
  and idempotent command, one transaction); low for behaviour.
- Recommendation: rehearse on a restored copy, then switch in a quiet window with
  `beat` and `worker` stopped.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-10 | Full rename of package and label (option C), one app (C1) first | User chose the full cleanup; splitting later keeps each transition small |
| 2026-12-10 | Transition as an idempotent management command, not a migration file | Migrations are generated per environment and never committed |
| 2026-12-10 | Reset and fake the migration history instead of rewriting old migration files | The regenerated `0001_initial` matches the models; rewriting 11 generated files is fragile |
| 2026-12-10 | Remove the three tracked baseline migrations; ignore generated ones in git | User rule: no migration file in the repository; they would also conflict with the regenerated history |
| 2026-12-10 | Keep the old history rows as `demo_archived` instead of deleting them | `--reverse` restores them exactly; they are ignored by Django because no app has that label |
| 2026-12-10 | Return early on a database without `demo_*` tables | CI `runtime-smoke` showed a fresh database has no `django_content_type` before the first `migrate` (fixed in `ea92ff9`) |

## Rules consulted

- `CLAUDE.md`
- `AGENTS.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`, `basemodel-audit.md`, `testing.md`
- `specs/repository-layout-cleanup/design.md`
