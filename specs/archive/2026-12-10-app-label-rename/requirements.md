---
slug: app-label-rename
title: Rename the Django app from demo to sentinel, tables and history included
author: Yasin Serhat Peker
area: platform
status: done
verification: full
created: 2026-12-10 17:41
updated: 2026-12-10 18:40
branches: chore/app-label-rename → core-development
---

# Rename the Django app from demo to sentinel, tables and history included

## Problem

The whole SentinelAI backend product (ingestion, detection, incidents, root-cause
analysis, workspaces) lives in a Django app named `demo`. The name suggests a demo, while
the real demo services live in `demo-services/`. The label `demo` also appears in every
table name (`demo_incident`, `demo_telemetryevent`, …), in the migration history, in
content types and in every Celery task name. `repository-layout-cleanup` kept the label
because a label change needs a database transition. This spec does that transition.

## Scope

**In:**

- Rename the Python package `backend/demo/` to `backend/sentinel/` and the app label
  `demo` to `sentinel` (`SentinelConfig`, `name = "sentinel"`, label `sentinel`).
- Rename the 20 database tables `demo_*` to `sentinel_*`, the 18 `Meta.indexes` indexes
  whose names Django derives from the table name, and the sequences of auto-increment
  keys.
- Move `django_content_type` rows from `demo` to `sentinel`.
- Reset the `demo` migration history: move its `django_migrations` rows to `demo_archived`
  (kept for `--reverse`), archive the
  locally generated migration files, generate a fresh `sentinel` history per environment
  and mark it applied with `migrate --fake-initial`.
- An idempotent management command that performs the transition with a dry-run mode and
  a reverse mode, run by `entrypoint.sh` before `makemigrations`.
- Remove the three tracked baseline migration files and the entrypoint step that copies
  them. The repository then holds no migration file, as the user requires, and nothing
  conflicts with the regenerated history.
- Add a `.gitignore` rule for generated migration files
  (`backend/*/migrations/[0-9]*.py`) so none can be committed by accident.
- Celery task names become `sentinel.tasks.*`; the beat schedule follows.
- Update every import, settings string, `mock.patch` target, CI test label, test
  settings, README and docs path.

**Out:**

- Splitting the app into several Django apps (option C2). A later spec can do it with
  the same transition mechanism.
- Renaming database constraint and index names that Django creates for single fields
  (foreign keys, `db_index`, `unique`) and does not track in migration state. They keep
  their `demo_` prefix; Django finds them by introspection.
- The demo services, the `demo-services/` folder, the demo order endpoint and the
  OpenTelemetry meter `sentinel.demo.queue`.
- Any model, field or API change.

**Existing behaviour preserved:** every API endpoint and response, every stored row,
model field, constraint and index, the dashboard, the demo services and the Docker
Compose topology.

## Acceptance criteria

- [x] Backend tests pass with the recorded baseline count:
  `python manage.py test sentinel --settings=config.test_settings` → `auto:test`
- [x] Unit tests for the transition command: no-op on a fresh database, full run on a
  `demo` database, second run is a no-op, `--dry-run` changes nothing, `--reverse`
  restores the `demo` state → `auto:test`
- [x] On a rehearsal copy of the local database: after the transition, `makemigrations
  sentinel --check --dry-run` reports no changes and `migrate --plan` is empty
  → `auto:check`
- [x] On the rehearsal copy: the row count of every table is identical before and after
  → `auto:check`
- [x] On the rehearsal copy: introspected columns, types, nullability, constraints and
  `Meta.indexes` names match the model state for all 20 models → `auto:check`
- [x] No `demo_*` table, `demo` content type or `demo` migration row remains after the
  transition → `auto:check`
- [x] Registered Celery tasks are the same 8 names under `sentinel.tasks.*`; beat sends
  and the worker completes them → `auto:check`
- [x] Management command names are unchanged (17 commands, plus the new `rename_demo_app`)
  → `auto:check`
- [x] A fresh stack from empty volumes starts healthy (CI `runtime-smoke`) → `auto:check`
- [x] `git ls-files 'backend/**/migrations/*.py'` lists only `__init__.py` → `auto:check`
- [x] CI `backend`, `frontend` and `runtime-smoke` pass → `auto:check`
- [x] A `pg_dump` backup of the local database exists before the real transition, and a
  restore into a scratch database succeeds → `manual:ops`
- [x] After the real transition, sign-in, overview, incidents and incident analysis
  work in the browser with the existing data → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/` → `backend/sentinel/` | Package rename (`git mv`), `apps.py` becomes `SentinelConfig` |
| `backend/demo/migrations/0001`–`0003` | Removed from source; only `migrations/__init__.py` stays |
| `.gitignore` | Ignore generated migration files |
| `backend/sentinel/management/commands/rename_demo_app.py` (new) | Idempotent transition with `--dry-run` and `--reverse` |
| `backend/entrypoint.sh` | Archive old volume migrations, run the transition before `makemigrations sentinel`, `migrate --fake-initial` on first run; baseline copy step removed |
| `backend/config/settings.py`, `test_settings.py`, `urls.py`, `celery.py` | App path, middleware, exception handler, auth backend, beat task names, `MIGRATION_MODULES`, telemetry stub |
| `backend/sentinel/tests/` | Imports and `mock.patch` targets; new transition tests |
| `.github/workflows/ci.yml` | `manage.py test sentinel` |
| `README.md`, `docs/`, `management/commands/README.md` | Paths and test labels |

## Open questions

Resolved by the user on 2026-12-10 (spec approved with the recommendations):

1. Package and label name: `sentinel`.
2. Timing: this rename lands before `fault-separation-analysis-accuracy` items 8 and 9
   start, so they begin on the final paths.
3. The repository holds no migration file; each environment generates its own. Rewording
   `CLAUDE.md` to match stays with the user.
4. Celery: new task names `sentinel.tasks.*`; at the switch `beat` is stopped and the
   `worker` queue drained first.
5. Backup folder: `~/Backups/sentinel-ai/` (outside the repository).
