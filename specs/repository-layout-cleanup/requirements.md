---
slug: repository-layout-cleanup
title: A clean, domain-grouped folder layout with unchanged behaviour
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-10 11:52
updated: 2026-12-10 17:08
branches: chore/repository-layout-cleanup, chore/frontend-module-layout → core-development
---

# A clean, domain-grouped folder layout with unchanged behaviour

## Problem

The repository root and most applications are already split sensibly (`backend/`,
`frontend/`, `demo-services/`, `telemetry/`, `workload/`, `docs/`, `specs/`). The hard
part to read is the Django app `backend/demo/`:

- 17 domain modules sit flat at the app root next to Django entry points: authentication
  (`access.py`, `auth_backend.py`, `auth_views.py`, `machine_authentication.py`),
  workspaces (`workspaces.py`, `workspace_scope.py`, `quota.py`), ingestion
  (`otlp_ingestion.py`), incidents (`incidents.py`, the 746-line `incident_analysis.py`),
  fault injection (`faults.py`), backend self-instrumentation (`telemetry.py`, which is
  easy to confuse with `telemetry_pipeline/`), and cross-cutting helpers
  (`exceptions.py`, `security.py`, `telemetry_recovery.py`).
- `detection/` mixes production detectors with offline benchmark code
  (`rcaeval_benchmark.py`, `petshop_benchmark.py`, `external_metrics.py`) and ~100 stored
  benchmark result JSON files.
- `tests/` holds 33 test modules in one flat folder; finding the tests of one domain means
  reading file names.
- `management/commands/` holds 18 commands with no visible grouping.

In `frontend/src`, three modules sit loose at the root (`auth.ts`, `workspace-context.ts`,
`demo-activity.ts`) and `analysis/` mixes incident analysis with experiment flow,
onboarding copy and the tour.

A new contributor cannot tell from the tree where a feature lives.

## Scope

**In:**

- Move flat `backend/demo/` domain modules into domain packages inside the same app
  (see `design.md` → Target layout, old → new table).
- Split benchmark code and stored results out of `detection/` into `detection/benchmarks/`.
- Group `backend/demo/tests/` into domain sub-packages.
- Add a short README catalogue to `management/commands/` that groups commands by purpose.
- Update every import, `mock.patch` target, settings string and doc path that names a
  moved module.
- Phase D, as a second pull request after the backend one: move the loose `frontend/src`
  root modules and split `frontend/src/analysis/`.

**Out:**

- Renaming the Django app or its label `demo`, moving models between apps, or any model,
  table or migration change.
- Renaming management commands, Celery tasks, URLs, API responses or settings keys.
- Splitting or rewriting the logic inside a module (for example cutting
  `incident_analysis.py` into several files). A pure move only; a split can follow as its
  own spec.
- Changes to `demo-services/`, `telemetry/`, `workload/`, `docs/` structure and the
  repository root.

**Existing behaviour preserved:** every API endpoint, Celery task name and beat schedule,
management command name and option, Docker Compose service, CI job, database table and
test outcome stays identical. Only Python/TypeScript module paths change.

## Acceptance criteria

- [x] The Django test suite passes with the same number of tests as the recorded baseline:
  `python manage.py test demo --settings=config.test_settings` → `auto:test`
- [x] Test discovery finds every test module in the new sub-packages (count equals the
  baseline count) → `auto:test`
- [x] Registered Celery task names are identical to the baseline list (all `demo.tasks.*`)
  → `auto:check`
- [x] `python manage.py help --commands` lists exactly the baseline command names
  → `auto:check`
- [x] The model state Django builds migrations from is identical before and after (every
  model's fields, options, bases and managers from `ModelState.from_model`), so
  `makemigrations` sees no change → `auto:check`
- [x] No reference to an old module path remains in code, configuration, `README.md` or
  `docs/` outside `docs/history/` (grep for the old dotted and slash paths returns
  nothing). Spec files keep the paths that were true when they were written → `auto:check`
- [x] `python manage.py check` passes with the normal settings → `auto:check`
- [x] Demo service tests still pass:
  `python -m unittest common.test_fault common.test_telemetry` → `auto:test`
- [ ] Frontend `npm test` and `npm run build` pass after Phase D → `auto:test`
- [ ] After Phase E no `*.test.ts` remains under `frontend/src/`; the same 153 test names
  pass from `frontend/tests/` and `npm run build` type-checks them → `auto:test`
- [ ] After Phase F no `src/analysis/` folder remains, no fault experiment export is left
  in `src/incidents/`, the same 153 test names pass and `npm run build` passes → `auto:test`
- [ ] The three CI checks `backend`, `frontend` and `runtime-smoke` pass on the pull
  request → `auto:check`
- [ ] After the fault-injection holdout has ended, a rebuilt local stack serves login,
  overview, incidents and incident analysis as before → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/*.py` (17 flat modules) | Moved into `auth/`, `workspaces/`, `ingestion/`, `incidents/`, `faults/`, `common/`, `views/`, `telemetry_pipeline/` |
| `backend/demo/detection/` | Benchmark modules and stored results move to `detection/benchmarks/` |
| `backend/demo/tests/` | Grouped into domain sub-packages, `helpers.py` stays at the top |
| `backend/demo/management/commands/` | Stays flat (Django requirement); a README groups the commands; one results path constant updated |
| `backend/config/settings.py`, `test_settings.py` | Dotted paths of middleware, exception handler, auth backend and the telemetry stub |
| `backend/demo/tasks.py`, `urls.py`, `views/`, `models/`, `serializers.py` | Stay in place; imports updated |
| `README.md`, `docs/**`, active specs | Path references updated (archive and history untouched) |
| `frontend/src` (Phase D, second pull request) | `api/`, `experiments/`, `onboarding/` folders; imports updated |

## Open questions

Resolved by the user on 2026-12-10 11:55:

1. Wait for `feature/llm-causal-grounding`, `memory-pressure-detection` and
   `presentation-ux-improvements` to merge into `core-development` before starting, because
   all three touch moved files.
2. Phase D (frontend) runs as a second pull request (`chore/frontend-module-layout`) after
   the backend pull request merges.
3. `incident_analysis.py` (746 lines) is split later in its own spec, after this pure move.
4. `workload/` stays at the repository root.
5. Package names are `auth/` (authentication, roles, machine principals) and `common/`
   (exceptions, middleware, backend instrumentation), not `accounts/` and `core/`.
