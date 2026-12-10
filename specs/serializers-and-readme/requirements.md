---
slug: serializers-and-readme
title: Split the API serializers by area and point the README at the detailed docs
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-10 19:32
updated: 2026-12-10 19:45
branches: chore/serializers-and-readme → core-development
---

# Split the API serializers by area and point the README at the detailed docs

## Problem

- `backend/sentinel/serializers.py` holds 24 serializer classes and five constants for
  every API area in one file, while the views that use them are already split by area
  under `views/`. Finding the request contract of one endpoint means scrolling the
  whole file.
- The README repeats details that live in better places and has drifted from them: its
  management command table lists 13 of the 22 commands that
  `management/commands/README.md` catalogues, and its feature backfill example still
  imports `demo.models` and `demo.telemetry_pipeline`, which no longer exist since
  `app-label-rename`. `docs/telemetry/feature-pipeline.md` has the same stale
  `demo.tasks` import.

## Scope

**In:**
- Replace `serializers.py` with a `serializers/` package whose modules mirror
  `views/` (`common`, `orders`, `ingestion`, `telemetry`, `incidents`,
  `detection`, `faults`). Classes and constants move unchanged; the views import from
  the matching module.
- README: replace the management command table with a link to the command catalogue,
  move the feature backfill example into `docs/telemetry/feature-pipeline.md`, and fix
  both stale `demo.*` imports to `sentinel.*`.

**Out:**
- Any change to a serializer's fields, validation or error codes; any API change.
- Rewriting the other README sections or translating `docs/`.
- Splitting `incidents/analysis.py` and the large Vue components (later specs).

**Existing behaviour preserved:** every endpoint, request validation and response stays
the same; the README keeps its setup, architecture and layout sections.

## Acceptance criteria

- [ ] Backend tests pass with the same 307 test ids:
  `python manage.py test sentinel --settings=config.test_settings` → `auto:test`
- [ ] `serializers.py` is gone; every class and constant exists exactly once in
  `serializers/` with an unchanged body (AST comparison) → `auto:check`
- [ ] `python manage.py check` passes and the list of URL patterns with their view
  classes (from `get_resolver()`) is unchanged → `auto:check`
- [ ] No `demo.<module>` import remains in `README.md` or `docs/` outside
  `docs/history/` → `auto:check`
- [ ] The README links to `backend/sentinel/management/commands/README.md`, and every
  command file has a row there → `auto:check`
- [ ] The corrected backfill example runs in the `api` container → `manual:api`
- [ ] CI `backend`, `frontend` and `runtime-smoke` pass → `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/sentinel/serializers.py` | Replaced by `serializers/` (7 modules + `__init__.py`) |
| `backend/sentinel/views/*.py` | Import from `..serializers.<area>` |
| `README.md` | Command table → link; backfill example → docs |
| `docs/telemetry/feature-pipeline.md` | Receives the backfill example; `demo.tasks` → `sentinel.tasks` |

## Open questions

Resolved by the user on 2026-12-10 (spec approved with the recommendation):

1. `serializers/__init__.py` re-exports nothing; each class has one import path, like `views/`.
