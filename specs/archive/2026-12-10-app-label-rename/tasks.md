---
slug: app-label-rename
title: Rename the Django app from demo to sentinel, tables and history included
author: Yasin Serhat Peker
area: platform
status: done
created: 2026-12-10 17:41
updated: 2026-12-10 18:40
---

# Tasks — Rename the Django app from demo to sentinel, tables and history included

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md` (all confirmed or not applicable,
  2026-12-10).
- [x] Cut `chore/app-label-rename` from `core-development`.
- [x] Record baselines: backend test count, Celery task names, command names, model
  state, per-table row counts of the local database.

## Phase 1 — Implement

- [x] `git mv backend/demo backend/sentinel`; `SentinelConfig`; rewrite imports, settings
  strings, `mock.patch` targets, beat schedule, `MIGRATION_MODULES`, test stub, CI label,
  README and docs.
- [x] Remove the tracked baseline migrations `0001`–`0003`; add the `.gitignore` rule.
- [x] Add `rename_demo_app` with `--dry-run` and `--reverse`.
- [x] Unit tests for the command: fresh database no-op, full run, idempotent rerun,
  dry run, reverse, refusal on mixed state.
- [x] Update `entrypoint.sh`: archive old volume migrations, run the transition,
  `makemigrations sentinel`, `migrate --fake-initial`; drop the baseline copy step.
- [x] Run the backend suite and compare with the baselines.

## Phase 2 — Rehearsal and switch

- [x] `pg_dump -Fc` backup to the agreed folder; restore into `sentinel_rehearsal`.
- [x] Rehearse the transition in a disposable container against `sentinel_rehearsal`
  with a copy of the volume migrations; run every database check; run `--reverse`;
  drop the rehearsal database.
- [x] Open the pull request; CI green.
- [x] Switch: stop `beat`, drain and stop `worker`, rebuild `api`, then `worker` and
  `beat`; check the logs and the database.
- [x] Browser check with the existing data.

## Phase 3 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Backend tests pass with baseline count | `auto:test` | 307 OK (300 baseline ids unchanged + 7 new) in a disposable container and CI `backend` |
| Transition command unit tests | `auto:test` | 7 tests in `sentinel.tests.platform.test_rename_demo_app` OK, including the empty-database case |
| Rehearsal: no model changes, empty migrate plan | `auto:check` | rehearsal and live: `No changes detected in app 'sentinel'`; `No planned migration operations.` |
| Rehearsal: row counts equal | `auto:check` | rehearsal: 20/20 tables identical; live: 20 joined, none lower, 3 grew from new ingestion only |
| Rehearsal: schema equals model state | `auto:check` | rehearsal and live: introspected columns, nullability, indexes and constraints — `schema problems: none` |
| No `demo` tables, content types or migration rows left | `auto:check` | live: `demo tables left: []`; content types `sentinel` 20; history `sentinel` 1, `demo_archived` 11 |
| Celery tasks renamed and running | `auto:check` | 8 registered `sentinel.tasks.*`; live beat sent and worker completed `aggregate_completed_telemetry_minute` and `purge_expired_telemetry` |
| Command names unchanged | `auto:check` | same 17 names plus `rename_demo_app` |
| Fresh stack starts healthy | `auto:check` | CI `runtime-smoke` pass on PR #67 after `ea92ff9`; local empty Postgres start healthy |
| No migration file tracked in git | `auto:check` | `git ls-files 'backend/**/migrations/*.py'` → only `backend/sentinel/migrations/__init__.py` |
| CI green | `auto:check` | PR #67: `backend`, `frontend`, `runtime-smoke` pass; core-development `76252e5` success |
| Backup taken and restorable | `manual:ops` | `~/Backups/sentinel-ai/sentinel-20261210T152754Z.dump` (132 MB) restored into a scratch database (20 `demo_*` tables), then dropped |
| Browser check after the switch | `manual:ui` | user confirmed on 2026-12-10 after the live switch |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: app-label-rename`.

## Evidence (10/12/2026)

- Baselines at `990f7b8`: 300 tests, 8 `demo.tasks.*`, 17 commands, 252-line model state.
- After the rename: 306 tests OK (300 identical ids + 6 new `rename_demo_app` tests);
  Celery tasks `sentinel.tasks.*`; 17 commands + `rename_demo_app`; model state identical
  except the app label and the 18 computed index names; `manage.py check` clean.
- Backup: `~/Backups/sentinel-ai/sentinel-20261210T145223Z.dump` (135 MB, 31 table data entries).
- Rehearsal on `sentinel_rehearsal` with the new image and a copy of the volume migrations:
  20 tables, 14 indexes, 8 sequences, 20 content types moved; 11 history rows to
  `demo_archived`; `sentinel.0001_initial` FAKED; `makemigrations --check` no changes;
  introspected schema matches the models; row counts of all 20 tables identical; API smoke
  200 (overview, 29 incidents, detail with a complete analysis).
- `--reverse` restored `demo_*` tables, 14 indexes, 8 sequences, 20 content types and 11
  `demo` history rows with identical row counts. Rehearsal database and image removed.
- Live switch 10/12/2026 18:28: beat stopped, queue empty, worker and api stopped;
  api rebuilt: 20 tables, 14 indexes, 8 sequences, 20 content types moved; 11 history rows
  to `demo_archived`; `sentinel.0001_initial` FAKED; volume migrations archived to
  `/app-local/_archive/demo-migrations-20261210T152836Z`; worker and beat restarted.
