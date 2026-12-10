---
slug: app-label-rename
title: Rename the Django app from demo to sentinel, tables and history included
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-10 17:41
updated: 2026-12-10 17:45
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
- [ ] Open the pull request; CI green.
- [ ] Switch: stop `beat`, drain and stop `worker`, rebuild `api`, then `worker` and
  `beat`; check the logs and the database.
- [ ] Browser check with the existing data.

## Phase 3 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Backend tests pass with baseline count | `auto:test` | pending |
| Transition command unit tests | `auto:test` | pending |
| Rehearsal: no model changes, empty migrate plan | `auto:check` | pending |
| Rehearsal: row counts equal | `auto:check` | pending |
| Rehearsal: schema equals model state | `auto:check` | pending |
| No `demo` tables, content types or migration rows left | `auto:check` | pending |
| Celery tasks renamed and running | `auto:check` | pending |
| Command names unchanged | `auto:check` | pending |
| Fresh stack starts healthy | `auto:check` | pending |
| No migration file tracked in git | `auto:check` | pending |
| CI green | `auto:check` | pending |
| Backup taken and restorable | `manual:ops` | pending |
| Browser check after the switch | `manual:ui` | pending |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: app-label-rename`.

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
