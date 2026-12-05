---
slug: codebase-cleanup
title: Clean up and reorganise the repository so a reader can follow it
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-05 09:56
updated: 2026-12-05 10:11
branches: feature/codebase-cleanup → main
---

# Clean up and reorganise the repository so a reader can follow it

## Problem

The repository grew through many short specs and experiments. A new reader cannot tell
what is current, what is history and where a feature lives:

- **Docs.** `docs/` holds 22 files. Several are dated one-off reports and raw `.jsonl`
  outputs (2026-11-27, 2026-11-29). Guides overlap with `README.md` and with each other.
- **Specs.** 24 specs are `active`. Many have no pending task and were never archived.
  Only 4 are in `specs/archive/`.
- **One-off scripts.** `tools/` has three holdout scripts that
  `run_full_fault_holdout` replaced. Some management commands were single analyses.
- **Backend.** One Django app (`demo`) holds every domain. `views.py` is 1021 lines,
  `telemetry_ingestion.py` 621, `models.py` 426.
- **Frontend.** `components/` mixes public pages and dashboard parts. Two components
  are imported nowhere (`SelectField.vue`, `TelemetryQuality.vue`). `styles.css` has
  506 lines, many with several rules packed on one line.
- **Root.** `AGENTS.md` and `CLAUDE.md` are identical copies.

## Scope

**In:**

- Remove dead code, dead files and superseded scripts, with proof that nothing uses them.
- Consolidate `docs/` into a few current guides. Move history into one place.
- Archive every spec that passes the archive gate. Report the ones that do not.
- Split large backend modules into packages by domain, inside the same Django app.
- Group frontend files by area (public, dashboard, shared). Reformat `styles.css`.
- Rewrite `README.md` around a short architecture map and "where to find what".

**Out:**

- Any behaviour, API, URL, contract, schema or UI change.
- New migrations, or moving models to another Django app (that would need migrations).
- Renaming the `demo` app label, database tables or environment variables.
- Dependency upgrades.
- Untracked iCloud copies ending in ` 2`. They are left alone and never staged.

**Existing behaviour preserved:** Every endpoint, route, screen, Celery task, management
command kept, the OTLP path, fault experiments and model training behave exactly as before.

## Acceptance criteria

- [ ] Backend test suite passes after every phase → `auto:test`
- [ ] Demo service tests pass → `auto:test`
- [ ] Frontend typecheck, tests and build pass after every phase → `auto:check`
- [ ] `docker compose config -q` passes and the stack starts healthy → `auto:check`
- [ ] `python manage.py makemigrations --check --dry-run` reports no changes → `auto:check`
- [ ] Every removed file or symbol is listed in `tasks.md` with the search proving no use → `manual:review`
- [ ] Each moved module keeps its import path working or every importer is updated → `auto:test`
- [ ] Dashboard, landing, login and contact pages look and behave as before → `manual:ui`
- [ ] OTLP ingestion still produces feature windows for all five services → `manual:api`
- [ ] `README.md` explains the architecture and where each area lives → `manual:review`
- [ ] Every finished or stale spec is archived; stale ones carry a closing reason → `manual:review`

## Affected areas

| Area | Planned change |
|---|---|
| `docs/` | Merge into current guides, move dated reports to `docs/history/` or remove |
| `specs/` | Archive finished specs, report the rest |
| `tools/`, unused commands | Remove after proof of no use |
| `backend/demo/` | Split `views.py`, `telemetry_ingestion.py`, `models.py` into packages |
| `frontend/src/` | Group by area, remove unused components, reformat CSS |
| Root | One agent rules file, rewritten `README.md` |

## Open questions

Resolved 2026-12-05 by the user:

1. `fix/otlp-runtime-signals` and `fix/landing-spa-links` are merged into `main` first.
   This work starts from the updated `main`.
2. Dated reports and `.jsonl` outputs move to `docs/history/`.
3. Analysis commands that the current workflow does not use are removed. See the keep and
   remove lists in `design.md`.
4. `CLAUDE.md` is the source of truth. `AGENTS.md` becomes a short pointer to it.
5. Old specs are archived. Specs that fail the archive gate are closed with a recorded
   reason instead of left `active`.
