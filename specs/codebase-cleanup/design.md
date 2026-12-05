---
slug: codebase-cleanup
title: Clean up and reorganise the repository so a reader can follow it
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-05 09:56
updated: 2026-12-05 10:11
---

# Design — Clean up and reorganise the repository so a reader can follow it

## Approach

The work is behaviour-preserving and runs in small phases. Each phase is one commit,
and every check runs before the next phase starts.

1. **Docs and specs.** Read every doc, merge current content into a few guides
   (architecture, local development, telemetry and OTLP, detection and experiments,
   operator access). Dated reports and `.jsonl` outputs move to `docs/history/`.
   Archive every old spec. A spec that fails the gate gets a dated closing note listing
   what was left and why, then moves to the archive.
2. **Dead code.** Prove each candidate unused with repository-wide search, then remove:
   `tools/`, unused components, unused service functions and the analysis commands in
   the remove list below. Static checks (`vulture` for Python, `vue-tsc` for the frontend)
   only suggest candidates. A search decides.
3. **Backend structure.** Inside the `demo` app:
   - `views.py` → `views/` package split by domain: `common` (shared permission and
     response shapes), `health`, `orders`, `ingestion`, `telemetry`, `overview`,
     `incidents`, `detection`, `faults`. `views/__init__.py` re-exports the names
     `urls.py` uses. Tests that patch a view dependency now name the submodule.
   - `telemetry_ingestion.py` → `telemetry_pipeline/` package: `schema`, `storage`,
     `features`, `quality`. The name `telemetry/` is taken by the API's own OpenTelemetry
     module `demo/telemetry.py`. Every importer moved to the new path in the same commit,
     so no re-export shim is kept.
   - `models.py` → `models/` package per domain: `orders`, `telemetry`, `detection`,
     `incidents`, `experiments`. The app label and default table names stay, so Django
     sees no model change.
4. **Frontend structure.** `components/public/` (landing, contact, theme and language
   menus), `components/shared/` (sign-in veil, loading skeleton, owl mark) and
   `components/dashboard/`. `styles.css` imports `styles/tokens.css`, `base.css`,
   `app.css`, `public.css` and `dashboard.css` in the original order. The cut follows
   existing section borders, so the built CSS stays identical. No class name changes.
5. **Root and README.** `CLAUDE.md` stays the source of truth. `AGENTS.md` becomes a
   short pointer to it. `README.md` rewritten: what SentinelAI is,
   architecture map, how to run, where each area lives, links to the guides.

### Management commands

None of these is used by Celery, the entrypoint, Compose or CI. The decision follows the
current workflow (collect data, train, run the holdout, score, decide).

| Keep | Why |
|---|---|
| `run_full_fault_holdout`, `verify_fault_experiments` | Fault experiments |
| `compare_fault_detectors`, `show_model_scores` | Scoring candidates and models |
| `finalize_fault_evaluations` | Re-scores recent experiments after a gap |
| `ensure_local_additive_schema` | Called by `entrypoint.sh` |
| `benchmark_rcaeval` | External validation result used in the thesis |
| `model_data_growth` | Readiness report; its helpers are imported by kept commands |

| Remove | Why |
|---|---|
| `backfill_corrected_queue_features` | One-off backfill, already applied, no reference |
| `compare_model_feature_variants` | One-off feature study (2026-11-27), result kept in `docs/history/` |
| `compare_controlled_model_transition` | One-off transition study, result kept in `docs/history/` |
| `model_feature_audit` | One-off audit (2026-11-27), result kept in `docs/history/` |
| `backfill_incidents` | One-off backfill for the correlation change |
| `monitor_local_telemetry`, `repair_local_telemetry_gaps` | Direct-sender era gap repair; OTLP replaced that path |

Their tests are removed with them. Shared helpers they define are moved before removal
if a kept file imports them.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no data, retention or schema change. Models move inside the same app and keep their tables`
- Migration required: no. `makemigrations --check` must stay clean.

### Authentication and query visibility

- Status: `not_applicable: no endpoint, permission or scope change`

### Mutation, audit and logging

- Status: `not_applicable: no state-changing path or log content change`

### Telemetry contract and privacy

- Status: `not_applicable: no schema, event or egress change`

### Operational safety

- Status: `confirmed`
- Rollback: every phase is a separate commit and can be reverted alone. Work starts from
  `main` after both in-flight branches are merged.

## Probe findings

- `docs/`: 22 files, 1405 lines. Dated: `detector-comparison-2026-11-27.md`,
  `feature-variant-preview-2026-11-27.md`, `model-feature-audit-2026-11-27.md`,
  `candidate-fault-holdout-2026-11-29.md` and `.jsonl`, `candidate-fault-holdout-round2-2026-11-29.md` and `.jsonl`.
- `tools/`: three scripts. No file references them.
- `backfill_corrected_queue_features` and `run_full_fault_holdout`: no reference outside
  their own file. `run_full_fault_holdout` is still in use (fault experiments).
- Frontend: `components/SelectField.vue`, `components/TelemetryQuality.vue` imported nowhere.
- `AGENTS.md` and `CLAUDE.md` are byte-identical.
- 24 specs are `active`. With no pending task: `reliable-observability-model-review`,
  `eight-distinct-faults-and-terminal-scores`, `dashboard-home-and-tour`,
  `dashboard-sentinel-design`, `dashboard-top-bar`, `llm-evidence-limits`, `llm-provider-retry`.

## Rejected alternatives

| Option | Why not |
|---|---|
| Split `demo` into several Django apps | Moving models between apps needs migrations, which agents must not create |
| One large refactor commit | A regression could not be traced or reverted alone |
| Reformat everything with a new formatter | Huge diff, hides the real changes |

## API and data contract

- Endpoint(s): unchanged.
- Event/schema fields: unchanged.
- Compatibility: URLs, routes, task names and command names that remain are unchanged.

## Impact analysis

- Changed: file locations, imports, docs, README, spec folders.
- Possibly affected: Celery task names (module path is part of the name). Task modules
  keep their path or set an explicit `name=`.
- Risk: a missed importer, or a Celery task renamed by a move. Covered by the full test
  suite, a stack start and a live OTLP check after each backend phase.
- Recommendation: start only after open question 1 is settled.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-05 | Keep the single `demo` Django app | No migrations |
| 2026-12-05 | Dated reports to `docs/history/` | Kept for the thesis |
| 2026-12-05 | `CLAUDE.md` is the source of truth | User decision |
| 2026-12-05 | Remove unused analysis commands (list above) | Not part of the current workflow |
| 2026-12-05 | Archive all old specs, stale ones with a closing reason | User decision |

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `backend/.ai/README.md`
- `frontend/.ai/README.md`
