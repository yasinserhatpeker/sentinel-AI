---
slug: repository-layout-cleanup
title: A clean, domain-grouped folder layout with unchanged behaviour
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-10 11:52
updated: 2026-12-10 17:20
---

# Tasks — A clean, domain-grouped folder layout with unchanged behaviour

## Phase 0 — Probe and gates

- [x] Read applicable rules and reference implementation.
- [x] Record all blocking decisions in `design.md` (start condition confirmed by the user,
  2026-12-10).
- [x] Confirm `feature/llm-causal-grounding` (PR #64, merge `8537744`),
  `memory-pressure-detection` (PR #54) and `presentation-ux-improvements` (PR #38) are
  merged into `core-development`.
- [x] Confirm the fault-injection holdout has ended (about 14:50; work started 17:03).
  No container was restarted or rebuilt.
- [x] Cut `chore/repository-layout-cleanup` from `origin/core-development` at `8537744`, in
  the worktree `.claude/worktrees/repository-layout-cleanup` (the main checkout is shared
  with another session and keeps its branch).
- [x] Record verification baselines on the new branch before any move, in a disposable
  container from the existing `sentinel-ai-api` image (`--network none`, source mounted):
  - 300 tests, OK; the 300 test ids (class and method)
  - 8 Celery tasks, all `demo.tasks.*`
  - 17 management commands of the `demo` app
  - the model state of every `demo` model
  - frontend baseline deferred to Phase D

## Phase 1 — Implement

Phases A–C were done in one pass with one script (moves via `git mv`, imports resolved
against the old locations and re-emitted for the new ones, `mock.patch` strings mapped),
and land in one commit (see design → Sequencing).

### A — Backend domain packages

- [x] Create `auth/`, `workspaces/`, `ingestion/`, `incidents/`, `faults/`, `common/`
  with docstring-only `__init__.py`.
- [x] `git mv` the 15 flat modules and `auth_views.py` per the old → new table.
- [x] Rewrite imports in `demo/`, `config/settings.py`, `config/test_settings.py`,
  `apps.py`, `urls.py`, `tasks.py`, `views/`, `models/`, `serializers.py`,
  `telemetry_pipeline/`, `detection/` and `management/commands/`.
- [x] Rewrite `mock.patch` targets in tests that name moved modules.
- [x] Run the test suite and `manage.py check`.

### B — Detection benchmarks

- [x] Create `detection/benchmarks/` and move `rcaeval_benchmark.py`, `rcaeval_llm.py`,
  `petshop_benchmark.py`, `external_metrics.py` and `external_results/final-e02884e/`.
- [x] Update imports, patch targets and `show_external_scores.DEFAULT_RESULTS`.
- [x] Run the test suite.

### C — Tests and command catalogue

- [x] Create the nine test sub-packages with `__init__.py` and move test modules per the
  table; every import in a moved test is now absolute (`from demo.… import …`).
- [x] Add `management/commands/README.md` with the grouped command list (wording from
  each command's `help`).
- [x] Update path and test-label references in `README.md` (repository layout table),
  `docs/detection/model-readiness-workload.md` and two frontend comments that name
  `backend/demo/faults.py`. Spec files are left as written (design → Decision log).
- [x] Run the test suite and compare the test ids with the baseline.

### D — Frontend (second pull request, `chore/frontend-module-layout`, after A–C merge)

- [x] Create `api/`, `experiments/`, `onboarding/`; `git mv` per the frontend table.
- [x] Update imports; run `npm test` and `npm run build`.

### E — Frontend tests (same pull request as D, after approval)

- [x] `git mv` every `src/**/*.test.ts` to the same path under `tests/`.
- [x] Rewrite relative imports and `vi.mock` paths; point the seven `import.meta.url`
  source reads at the matching `src/` folder; add `tests/**/*.ts` to `tsconfig.json`.
- [x] Run `npm test` and `npm run build`; compare the test names with the Phase D run.

### F — Frontend domain folders (own pull request, `chore/frontend-domain-folders`)

- [x] F1: `git mv src/analysis src/incidents`, `tests/analysis tests/incidents`; rewrite imports.
- [x] F2: move the fault exports of `types`, `service`, `state`, `labels` to `experiments/`;
  shared `request`/`scoped` to `api/request.ts`; move the fault test cases with them.
- [x] Run `npm test` and `npm run build`; compare the test names with the Phase E run.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Test suite passes, count equals baseline | `auto:test` | `python manage.py test demo --settings=config.test_settings -v 2 --parallel 1` in a disposable `sentinel-ai-api` container: Ran 300 tests, OK (baseline 300, OK), 2026-12-10 |
| Test discovery count equals baseline | `auto:test` | The 300 test ids (module, class, method) are identical to the baseline; only the package path differs, 2026-12-10 |
| Celery task names identical to baseline | `auto:check` | `app.tasks` after `import_default_modules()`: the same 8 `demo.tasks.*` names, diff empty, 2026-12-10 |
| `manage.py help --commands` identical to baseline | `auto:check` | `get_commands()` for app `demo`: the same 17 names, diff empty, 2026-12-10 |
| Model state unchanged (no migration) | `auto:check` | `ModelState.from_model` for every `demo` model (fields, options, bases, managers): diff empty after removing memory addresses, 2026-12-10 |
| No old module path left outside `docs/history/` and spec records | `auto:check` | grep for the old dotted and slash paths in `*.py`, `*.md`, `*.yml`, `*.yaml`, `*.sh`, `*.ts`, `*.vue`, `*.json` outside `specs/` and `docs/history/`: no match, 2026-12-10 |
| `manage.py check` passes | `auto:check` | `python manage.py check` with the normal settings: no issues, 2026-12-10 |
| Demo service tests pass | `auto:test` | `python -m unittest common.test_fault common.test_telemetry`: Ran 15 tests, OK, 2026-12-10 (no demo-service file changed) |
| Frontend tests and build pass after Phase D | `auto:test` | `node:22-alpine`, `npm ci`: `vitest run` 153 tests in 37 files pass, the 153 test names identical to `core-development` `76252e5`; `npm run build` (`vue-tsc --noEmit && vite build`) passes; 13 files moved, 23 importers rewritten by resolving each relative import, none unresolved, 2026-12-10 |
| Frontend tests moved to `tests/` (Phase E) | `auto:test` | 37 files moved, 0 `*.test.ts` left under `src/`, no unresolved import; `node:22-alpine`, `npm ci`: `vitest run` 153 tests in 37 files pass, and the 153 file-and-test names equal the Phase D run (`1b6123a`); `npm run build` with `tests/**/*.ts` in `tsconfig.json` passes, 2026-12-10 |
| Frontend domain folders (Phase F) | `auto:test` | `src/analysis/` gone (14 modules now in `src/incidents/`, 27 importers rewritten, none unresolved); fault exports of `types`, `service`, `state`, `labels` moved to `src/experiments/`, `request`/`scoped` to `src/api/request.ts`; no fault experiment export left in `src/incidents/`. `node:22-alpine`, `npm ci`: `vitest run` 153 tests in 38 files pass (the two fault cases of `state.test.ts` now in `tests/experiments/state.test.ts`), the 153 test names equal `core-development` `7ae611c`; `npm run build` passes, 2026-12-10 |
| CI `backend`, `frontend`, `runtime-smoke` green | `auto:check` | PR #65 at `e4c5a10`: all 3 checks passed, mergeable, 2026-12-10 |
| Rebuilt stack serves login, overview, incidents, analysis | `manual:ui` | Partly done, 2026-12-10: `api`, `worker`, `beat` rebuilt from `e4c5a10` (`docker compose -p sentinel-ai up -d --build --no-deps`). All three healthy. On the real database, `makemigrations demo` says "No changes detected" and `migrate` has nothing to apply. The worker registers the same 8 `demo.tasks.*`; beat-sent `recover_expired_fault_experiments` and `aggregate_completed_telemetry_minute` succeed. `/api/health/` and the dashboard answer 200. Read-only API calls as the superuser (Django test client in the `api` container): services, overview, incident list (29 incidents in 2 days) and incident detail with a stored complete analysis all 200. Pending: sign-in and screens in the browser, which need the user's own login |
| Real-database migration check | `auto:check` | `makemigrations demo --noinput` at `api` start against the persisted runtime migrations: "No changes detected in app 'demo'", 2026-12-10 |

- [ ] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: repository-layout-cleanup`.
