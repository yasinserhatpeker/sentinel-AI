---
slug: repository-layout-cleanup
title: A clean, domain-grouped folder layout with unchanged behaviour
author: Yasin Serhat Peker
area: platform
status: done
created: 2026-12-10 11:52
updated: 2026-12-10 19:40
---

# Design — A clean, domain-grouped folder layout with unchanged behaviour

## Approach

Pure moves inside the existing Django app `demo`. The app label, models, tables,
migrations, Celery task names, URL patterns and command names do not change. Each domain
gets one package; Django's own entry points (`apps.py`, `urls.py`, `tasks.py`,
`serializers.py`, `models/`, `views/`, `migrations/`, `management/commands/`) stay where
Django and Celery look for them.

New packages have an `__init__.py` with a one-line docstring and **no re-exports**. Callers
import from the defining module (`from demo.incidents.analysis import …`). This keeps
`mock.patch` targets unambiguous: patching a re-exported name does not affect calls made
inside the defining module. The existing re-exports in `detection/__init__.py`,
`models/__init__.py` and `views/__init__.py` stay as they are. No compatibility shims are
left at old paths, so a stale import fails loudly in tests instead of working by accident.

### Target layout — backend

```text
backend/
  config/                      (unchanged, dotted paths updated in settings)
  demo/                        Django app, label `demo` (unchanged)
    apps.py  urls.py  tasks.py  serializers.py      stay (Django/Celery entry points)
    models/  migrations/                            stay
    views/                                          stays, gains auth.py
    auth/                      who may call the API
      permissions.py  backends.py  machine_auth.py
    workspaces/                tenant scope and service registry
      scope.py  resolution.py  service_registry.py
    ingestion/                 OTLP decoding into telemetry.v1
      otlp.py
    telemetry_pipeline/        raw → minute aggregates → feature windows (stays)
      storage.py  features.py  quality.py  schema.py  recovery.py
    detection/                 production detectors (stays)
      base.py  baseline.py  isolation_forest.py  sequences.py  service.py
      training_data.py  readiness.py  promotion.py  comparison.py  evaluation.py
      benchmarks/              offline external benchmarks
        rcaeval.py  rcaeval_llm.py  petshop.py  external_metrics.py
        results/final-e02884e/*.json
    incidents/                 correlation and advisory analysis
      correlation.py  analysis.py
      (root_cause_engine.py — added later by fault-separation-analysis-accuracy item 8)
    faults/                    bounded fault injection and ground truth
      orchestration.py
    common/                    cross-cutting helpers
      exceptions.py  middleware.py  instrumentation.py
    management/commands/       stays flat (Django requirement) + README.md catalogue
    tests/
      helpers.py
      auth/  workspaces/  ingestion/  telemetry/  detection/
      benchmarks/  incidents/  faults/  platform/
```

### Old → new paths — backend modules

| Old path (`backend/demo/…`) | New path (`backend/demo/…`) |
|---|---|
| `access.py` | `auth/permissions.py` |
| `auth_backend.py` | `auth/backends.py` |
| `machine_authentication.py` | `auth/machine_auth.py` |
| `auth_views.py` | `views/auth.py` |
| `workspace_scope.py` | `workspaces/scope.py` |
| `workspaces.py` | `workspaces/resolution.py` |
| `quota.py` | `workspaces/service_registry.py` |
| `otlp_ingestion.py` | `ingestion/otlp.py` |
| `telemetry_recovery.py` | `telemetry_pipeline/recovery.py` |
| `incidents.py` | `incidents/correlation.py` |
| `incident_analysis.py` | `incidents/analysis.py` |
| `faults.py` | `faults/orchestration.py` |
| `exceptions.py` | `common/exceptions.py` |
| `security.py` | `common/middleware.py` |
| `telemetry.py` (backend's own OpenTelemetry setup) | `common/instrumentation.py` |
| `detection/rcaeval_benchmark.py` | `detection/benchmarks/rcaeval.py` |
| `detection/rcaeval_llm.py` (arrives with `feature/llm-causal-grounding`) | `detection/benchmarks/rcaeval_llm.py` |
| `detection/petshop_benchmark.py` | `detection/benchmarks/petshop.py` |
| `detection/external_metrics.py` | `detection/benchmarks/external_metrics.py` |
| `detection/external_results/final-e02884e/` | `detection/benchmarks/results/final-e02884e/` |

### Old → new paths — backend tests

| New package (`backend/demo/tests/…`) | Modules moved in |
|---|---|
| `auth/` | `test_auth.py`, `test_operator_access.py` |
| `workspaces/` | `test_workspaces.py`, `test_projects.py` |
| `ingestion/` | `test_telemetry_ingestion.py`, `test_otlp_ingestion.py`, `test_deployments.py` |
| `telemetry/` | `test_feature_pipeline.py`, `test_telemetry_quality_api.py`, `test_telemetry_series.py`, `test_local_telemetry_repair.py` |
| `detection/` | `test_baseline_detectors.py`, `test_isolation_forest.py`, `test_evaluation_sequences.py`, `test_detector_comparison.py`, `test_model_promotion.py`, `test_model_readiness.py` |
| `benchmarks/` | `test_rcaeval_benchmark.py`, `test_petshop_benchmark.py`, `test_external_metrics.py`, `test_rcaeval_llm.py` |
| `incidents/` | `test_incidents.py`, `test_incident_noise.py`, `test_analysis_api.py`, `test_analysis_accuracy.py`, `test_grounded_context.py` |
| `faults/` | `test_fault_experiments.py`, `test_fault_score_commands.py`, `test_holdout_gap.py` |
| `platform/` | `test_tasks.py`, `test_orders.py`, `test_system_overview.py`, `test_local_schema_command.py` |
| (top level) | `helpers.py`, `__init__.py` stay |

`from .helpers import …` becomes `from demo.tests.helpers import …`.

### Management commands

Django discovers commands only as flat modules in `management/commands/`, so the files
and names stay. A `management/commands/README.md` groups them:

- Setup and local repair: `assign_demo_workspace`, `ensure_local_additive_schema`,
  `set_account_plan`, `set_workspace_plan`
- Fault experiments: `run_full_fault_holdout`, `verify_fault_experiments`,
  `finalize_fault_evaluations`
- Model and detector reports: `show_model_scores`, `compare_fault_detectors`,
  `model_data_growth`, `incident_noise_report`
- External benchmarks: `benchmark_rcaeval`, `benchmark_petshop`, `benchmark_rcaeval_llm`,
  `show_external_scores`
- Analysis accuracy: `show_analysis_accuracy`, `compare_analysis_context`

`show_external_scores.DEFAULT_RESULTS` changes to
`parents[2] / "detection" / "benchmarks" / "results" / "final-e02884e"`.

### Target layout — frontend (Phase D, second pull request)

| Old path (`frontend/src/…`) | New path (`frontend/src/…`) |
|---|---|
| `auth.ts` | `api/auth.ts` |
| `workspace-context.ts` | `api/workspace-context.ts` |
| `demo-activity.ts`, `demo-activity.test.ts` | `experiments/demo-activity.ts`, `.test.ts` |
| `analysis/experiment-flow.ts`, `.test.ts` | `experiments/experiment-flow.ts`, `.test.ts` |
| `analysis/fault-presets.ts`, `.test.ts` | `experiments/fault-presets.ts`, `.test.ts` |
| `analysis/greeting.ts`, `.test.ts` | `onboarding/greeting.ts`, `.test.ts` |
| `analysis/home-copy.ts` | `onboarding/home-copy.ts` |
| `analysis/tour.ts`, `.test.ts` | `onboarding/tour.ts`, `.test.ts` |

`components/`, `views/`, `stores/`, `router/`, `i18n/`, `styles/`, `telemetry/`,
`workspace/` and the rest of `analysis/` stay. Tests stay next to their module, so Vitest
discovery (`*.test.ts`) needs no change. (Superseded on 2026-12-10: Phase E moved the tests
to `frontend/tests/`, Phase F renamed `analysis/` to `incidents/`.)

### Target layout — frontend tests (Phase E, proposed 2026-12-10)

The user chose to move the 37 frontend test files out of `src/` into `frontend/tests/`,
mirroring the `src/` folders (`src/analysis/state.ts` → `tests/analysis/state.test.ts`),
like the backend's `sentinel/tests/<area>/`. This supersedes the Phase D note that tests
stay next to their module.

- `git mv src/<path>.test.ts tests/<path>.test.ts` for every test; the folder structure
  under `tests/` is the same as under `src/`.
- Relative imports are rewritten by resolving each one (`./state` → `../../src/analysis/state`),
  including `vi.mock(...)` paths. No path alias is added, so `vite.config.ts` stays as is.
- Seven tests read source files through `new URL(path, import.meta.url)`. Their base
  becomes the matching `src/` folder (`new URL("../../src/<dir>/", import.meta.url)`), so
  each relative path keeps pointing at the same file. The source scans already skip
  `*.test.ts`, so what they check does not change.
- `tsconfig.json` `include` adds `tests/**/*.ts`, so `vue-tsc` still type-checks tests.
- Vitest's default `include` finds `tests/**/*.test.ts`; no config change. The frontend
  image copies the whole folder (`COPY . ./`), so nothing changes there either.

### Target layout — frontend domain folders (Phase F, proposed 2026-12-10)

`src/analysis/` mixes incident screens, detection notices, fault experiment helpers and
the shared API types under a name that says nothing about the domain. Every other
domain folder (`telemetry/`, `workspace/`, `experiments/`) already holds its own
`service.ts`, `types.ts` and logic.

**F1 — rename (pure move).** `git mv src/analysis src/incidents` and
`tests/analysis tests/incidents`. All 14 modules stay whole: `incident-story`,
`incident-timeline`, `sentinel-finding`, `sentinel-voice`, `analysis-language`, `retry`,
`held-action` (only `IncidentsView` uses it), `spread-layout`, `use-baselines`,
`detection-notice`, `labels`, `state`, `service`, `types`.

**F2 — fault code to `experiments/` (splits four files).** Fault experiment code now
sits inside incident files. It moves next to `experiment-flow` and `fault-presets`:

| From (`src/incidents/…`) | To (`src/experiments/…`) |
|---|---|
| `types.ts`: `FaultExperiment`, `FaultListResponse`, `FaultResponse`, `DetectorEvaluation`, `EvaluationListResponse` | `types.ts` |
| `service.ts`: `getFaultExperiments`, `create/stop/repeatFaultExperiment`, `getEvaluations` | `service.ts` |
| `state.ts`: `faultRemainingSeconds`, `activeFaults`, `normalizedFaultDuration` | `state.ts` |
| `labels.ts`: `experimentStatusLabel`, `faultCountdownLabel`, `FAULT_LABELS`, `faultTypeLabel` | `labels.ts` |

The private `request`/`scoped` helpers that both services need move to
`src/api/request.ts`, unchanged. Function bodies, copy keys and exported names do not
change; only their module does. Tests follow their functions: the fault cases of
`state.test.ts` move to `tests/experiments/state.test.ts` under the same `describe`
and `it` names.

### Follow-up placement

`fault-separation-analysis-accuracy` item 8 (deterministic root-cause engine, approved
2026-12-10) is built after this refactor lands, on its own branch from `core-development`.
Its module goes to `sentinel/incidents/root_cause_engine.py`, next to `incidents/analysis.py`,
not to the app root. Item 9 (correlation v4, approved 2026-12-10) edits
`sentinel/incidents/correlation.py`, the former `demo/incidents.py`. (The app package is
`sentinel` since `app-label-rename`, 2026-12-10.)

### What stays put

- Repository root: `backend/`, `frontend/`, `demo-services/`, `telemetry/`, `workload/`,
  `docs/`, `specs/`, `docker-compose.yml`, `.github/`, `.env.example`.
- `demo-services/` (Django + Celery demo services with a shared `common/` package): each
  service already follows one layout.
- `telemetry/` (collector config and README) and `docs/` (already split into `detection/`,
  `guides/`, `history/`, `incidents/`, `project/`, `research/`, `telemetry/`).
- `backend/config/`, `backend/Dockerfile`, `backend/entrypoint.sh`, `backend/manage.py`.

### How everything keeps working

- **Imports:** every `from .x`/`from ..x`/`demo.x` import of a moved module is rewritten;
  verified by the full test suite and `manage.py check`.
- **`mock.patch` targets:** strings such as `demo.incident_analysis.urllib.request.urlopen`,
  `demo.incident_analysis.call_external_llm`, `demo.faults._send_control`,
  `demo.incidents.correlate_window`, `demo.incidents.resolve_quiet_incidents`,
  `demo.detection.service.score_feature_window` and the patch targets inside management
  command tests are rewritten to the new defining module. A grep for every old dotted path
  must return nothing.
- **Settings strings:** `demo.security.SecurityHeadersMiddleware` →
  `demo.common.middleware.SecurityHeadersMiddleware`; `demo.exceptions.demo_exception_handler`
  → `demo.common.exceptions.demo_exception_handler`;
  `demo.auth_backend.UsernameOrEmailBackend` →
  `demo.auth.backends.UsernameOrEmailBackend`. In `config/test_settings.py` the stub
  `sys.modules["demo.telemetry"]` becomes `sys.modules["demo.common.instrumentation"]`;
  `apps.py` imports `configure_telemetry` from the same path.
- **Celery:** `tasks.py` stays at `demo/tasks.py`, so `app.autodiscover_tasks()` still finds
  it and every task keeps its name `demo.tasks.<function>`. `CELERY_BEAT_SCHEDULE` and any
  message already queued in Redis stay valid.
- **Management commands:** files and names unchanged; `entrypoint.sh` keeps calling
  `ensure_local_additive_schema` and `assign_demo_workspace`.
- **Docker/Compose:** build contexts (`./backend`, `./frontend`, `./demo-services`,
  `./workload`, `./telemetry`) are unchanged. `entrypoint.sh` copies `/app` into
  `/app-local` after deleting every non-migration file there, so old module files do not
  linger in the copy. The generated migration volume path `demo/migrations` is unchanged.
- **CI:** `python manage.py test demo --settings=config.test_settings` discovers tests in
  sub-packages because each has an `__init__.py`; the demo service test command and the
  frontend commands are unchanged. No workflow edit is needed.
- **Test labels in docs:** labels such as `demo.tests.test_model_readiness` become
  `demo.tests.detection.test_model_readiness`.

### Sequencing

1. Wait until `feature/llm-causal-grounding` (uncommitted work on `incident_analysis.py`,
   `detection/rcaeval_llm.py`, `benchmark_rcaeval_llm.py`, `compare_analysis_context.py`,
   several tests and the `fault-separation-analysis-accuracy` spec),
   `memory-pressure-detection` and `presentation-ux-improvements` are all merged into
   `core-development` (user decision, 2026-12-10).
2. Do not restart, rebuild or stop any container while the fault-injection holdout runs
   (until about 14:50 local time on 2026-12-10). Implementation and unit tests are
   source-only; the manual stack check waits for the holdout to end.
3. Cut `chore/repository-layout-cleanup` from the updated `core-development`.
4. Phases A, B and C land as one commit, because every commit needs the user's approval
   and the phases share the same import rewrite. Phase D (frontend) follows as a second
   pull request from `chore/frontend-module-layout` after the backend pull request
   merges. Moves and their import fixes land in the same commit, so git rename detection
   keeps file history (`git log --follow`); all 132 moves are detected as renames.
5. Open the pull request quickly after the cut and merge it before new feature branches
   start, so few branches need a rebase across renames.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no model, table, field or retention rule changes; only module paths move`
- Scope, source and retention/deletion behaviour: unchanged.
- Migration required: no. `makemigrations demo --check --dry-run` must report no changes.

### Authentication and query visibility

- Status: `not_applicable: permission classes, authentication backends and workspace scoping move unchanged; settings point to the new dotted paths`
- Access mode and scope: unchanged.
- Denial behaviour: unchanged; covered by the existing denial tests.

### Mutation, audit and logging

- Status: `not_applicable: no state-changing path, audit field or log content changes`
- State-changing paths: unchanged.
- Audit and safe logging decision: logger names that use `__name__` change with the module
  path (for example `demo.incident_analysis` → `demo.incidents.analysis`). No logging
  config filters on these names today.

### Telemetry contract and privacy

- Status: `not_applicable: no schema, attribute, redaction or egress change`
- Schema/version and cardinality controls: unchanged.
- Redaction and external-egress decision: unchanged; the LLM call and its redaction move
  as-is.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: fault-injection code moves
  unchanged and keeps its demo-only controls. Celery task names stay, so retries and
  queued messages are unaffected. Rollback is reverting the merge commit.
- Start condition confirmed by the user on 2026-12-10: begin only after the three active
  branches in Sequencing have merged and the fault-injection holdout has ended.

## Probe findings

- `backend/config/celery.py` — `autodiscover_tasks()`; task names derive from
  `demo.tasks`, beat schedule in `config/settings.py` names five of them.
- `backend/config/settings.py` — three dotted strings name moved modules (middleware,
  exception handler, auth backend).
- `backend/config/test_settings.py` — stubs `demo.telemetry` through `sys.modules`; must
  follow the move or tests would start real OpenTelemetry exporters.
- `backend/demo/workspace_scope.py` — `WorkspaceManager` has no `use_in_migrations` and
  `WorkspaceOwned` is abstract, so neither is written into migrations; moving the module
  does not touch migration files. Tracked migrations `0001`–`0003` reference only
  `demo.<model>` labels.
- `backend/demo/management/commands/show_external_scores.py` — results path built from
  `__file__` parents; must follow the data move.
- `backend/demo/tests/` — about 60 `mock.patch` strings name moved modules.
- `backend/entrypoint.sh` — wipes non-migration files in `/app-local` before copying, so
  renamed modules leave no stale copies.
- `.github/workflows/ci.yml` — runs `manage.py test demo`; no module path is named.
- `demo-services/` — Django + Celery services, already uniform; not Flask.
- `frontend/src` — tests are co-located `*.test.ts`; Vitest needs no config change.

## Rejected alternatives

| Option | Why not |
|---|---|
| Split `demo` into several Django apps (`ingestion`, `incidents`, …) | Changes app labels and table names and needs migrations, which agents may not generate; high risk for the live database volume |
| Rename the app from `demo` to `sentinel` | Same migration and table-name problem; the label also appears in every FK string |
| Leave shims at old paths that re-export the new modules | Hides stale imports and makes `mock.patch` targets ambiguous |
| Re-export public names from each new package `__init__.py` | Same `mock.patch` ambiguity; two import paths for one name |
| Group management commands in sub-folders | Django does not discover commands in sub-folders |
| Split `incident_analysis.py` in the same change | Mixes a move with a logic split; harder review and conflicts with the accuracy work |

## API and data contract

- Endpoint(s): unchanged.
- Event/schema fields: unchanged.
- Query parameters and response shape: unchanged.
- Compatibility: only Python import paths, test labels and frontend import paths change.
  Any open branch that edits a moved file must rebase; git rename detection carries most
  edits across.

## Impact analysis

- Changed: module locations in `backend/demo/`, test layout, three settings strings, one
  test-settings stub, one results-path constant, path references in docs; Phase D frontend
  imports.
- Possibly affected: open branches that touch moved files; local scripts or notes that use
  old test labels such as `demo.tests.test_incidents`.
- Risk: medium for merge conflicts, low for behaviour (no logic changes, full test suite
  and CI guard it).
- Recommendation: implement right after the active feature branches merge, in one short
  pull request.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-10 | Keep one Django app with label `demo` | No migrations or table renames |
| 2026-12-10 | Keep Django/Celery entry points in place | Task names, autodiscovery and command discovery stay identical |
| 2026-12-10 | No re-exports or shims at old paths | Unambiguous imports and `mock.patch` targets |
| 2026-12-10 | Pure moves only, no logic splits | Reviewable diff, rename history kept |
| 2026-12-10 | Start after `feature/llm-causal-grounding`, `memory-pressure-detection` and `presentation-ux-improvements` merge, and after the holdout | Avoid conflicts with open work on moved files and do not disturb running containers |
| 2026-12-10 | Package names `auth/` and `common/` (user choice) | Clearer than `accounts/` and `core/` |
| 2026-12-10 | Root-cause engine (other spec, item 8) goes to `incidents/root_cause_engine.py` after this refactor | Keeps the app root free of domain modules |
| 2026-12-10 | Item 9 (correlation v4) edits `incidents/correlation.py` | Former `demo/incidents.py` |
| 2026-12-10 | Phases A–C in one commit, not one per phase | Every commit needs the user's approval; the phases share one import rewrite |
| 2026-12-10 | Model-state comparison instead of `makemigrations --check` | Source holds only baseline migrations, so `--check` reports the local runtime changes both before and after; comparing `ModelState` directly proves no change |
| 2026-12-10 | Other specs' old paths are not rewritten | Spec probe findings record what was true when written |
| 2026-12-10 | Frontend moves in a second pull request | `presentation-ux-improvements` touches the dashboard; smaller reviews |
| 2026-12-10 | Split of `incident_analysis.py` deferred to its own spec; `workload/` stays at the root | Keep this change a pure move |
| 2026-12-10 | Frontend tests move to `frontend/tests/` mirroring `src/` (Phase E), superseding "tests stay next to their module" | User choice: `src/` holds only application code, as in the backend |
| 2026-12-10 | `src/analysis/` becomes `src/incidents/` (F1); fault experiment code moves to `src/experiments/` (F2) | The folder name tells the domain; every domain folder holds its own service, types and logic |

## Rules consulted

- `CLAUDE.md`
- `AGENTS.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`, `basemodel-audit.md`, `drf-viewsets.md`,
  `queryset-authorization.md`, `testing.md`
- `frontend/.ai/project-conventions.md`, `frontend-ai-rules.md`,
  `template-module-services.md`
