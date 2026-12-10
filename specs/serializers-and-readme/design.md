---
slug: serializers-and-readme
title: Split the API serializers by area and point the README at the detailed docs
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-10 19:32
updated: 2026-12-10 19:45
---

# Design — Split the API serializers by area and point the README at the detailed docs

## Approach

### Serializer modules

Each class goes to the module named after the view module that uses it; a class used by
two areas goes to `common`.

| Module (`serializers/…`) | Contents | Used by `views/…` |
|---|---|---|
| `common.py` | `ENVIRONMENT_PATTERN`, `EnvironmentField`, `BoundedAnalysisQuerySerializer`, `LocalEnvironmentSerializer` | `detection`, `faults`, and the modules below |
| `orders.py` | `OrderCreateSerializer`, `OrderSerializer` | `orders` |
| `ingestion.py` | `MetricSerializer`, `TelemetryContextSerializer`, `TelemetryEventSerializer`, `TelemetryBatchSerializer`, `TechnicalEvidenceEventSerializer`, `TechnicalEvidenceBatchSerializer`, `CONTROL_CHARACTERS`, `DeploymentEventSerializer`, `DeploymentBatchSerializer` | `ingestion` |
| `telemetry.py` | `TelemetryServiceQuerySerializer`, `TelemetryQualityQuerySerializer`, `TelemetryAggregateQuerySerializer`, `SERIES_BUCKETS`, `SERIES_MAX_POINTS`, `TelemetrySeriesQuerySerializer`, `TraceQuerySerializer` | `telemetry`, `overview` |
| `incidents.py` | `IncidentQuerySerializer`, `ANALYSIS_LANGUAGES`, `IncidentActionSerializer`, `IncidentStatusSerializer` | `incidents` |
| `detection.py` | `ModelTrainSerializer`, `LstmPrototypeTrainSerializer` | `detection` |
| `faults.py` | `FaultExperimentCreateSerializer` | `faults` |

`TraceQuerySerializer` sits in `telemetry` because only `views/telemetry.py` uses it.
The probe confirms which names each view imports; the split is done with an AST script
that copies each top-level statement verbatim and adds only the imports a module needs.
`git mv serializers.py serializers/ingestion.py` keeps the history of the largest part.

### README and docs

- "Management commands": keep the `docker compose exec api python manage.py <command>`
  line and the eight fault type names; replace the 13-row table with a link to the
  grouped catalogue of all 22 commands.
- "Telemetry and detection pipeline": keep the diagram and the reading list; move the
  backfill snippet to `docs/telemetry/feature-pipeline.md` next to the existing
  `backfill_telemetry_features` example, with `sentinel.*` imports.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no model, query or retention change`
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: permission classes and workspace scoping stay in the views; serializers only move`

### Mutation, audit and logging

- Status: `not_applicable: no state-changing path or log line changes`

### Telemetry contract and privacy

- Status: `not_applicable: ingestion serializers keep every field, bound and error code; the AST check proves identical bodies`

### Operational safety

- Status: `confirmed`
- Pure move plus documentation. Rollback is a revert; no deployment step beyond the
  normal `api` rebuild.

## Probe findings

- `backend/sentinel/serializers.py` — 326 lines, 24 classes, 5 constants; imported only
  by 7 view modules (`from ..serializers import (...)`), never by tests.
- `README.md:252–266` — backfill example imports `demo.models`, `demo.telemetry_pipeline`.
- `docs/telemetry/feature-pipeline.md:31` — `from demo.tasks import backfill_telemetry_features`.
- `README.md` "Management commands" lists 13 commands; the catalogue lists all 22 command
  files (checked with `comm`, no difference).

## Rejected alternatives

| Option | Why not |
|---|---|
| Move each serializer into its domain package (`incidents/serializers.py`) | Views stay layer-based under `views/`; mixing both layouts makes lookup harder |
| Re-export everything from `serializers/__init__.py` | Two import paths per class; hides which area owns a contract |
| Shorten every README section now | Larger review; the setup sections are current and used |

## API and data contract

- Endpoint(s): unchanged.
- Compatibility: only Python import paths inside the app change.

## Impact analysis

- Changed: one module split into seven, seven view imports, README, one docs page.
- Possibly affected: open specs that name `serializers.py` in their affected-areas
  table (`presentation-ux-improvements`) — they keep their wording; their implementer
  uses the new module.
- Risk: low; tests, `check` and the AST comparison cover the move.
- Recommendation: one pull request.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-10 | Serializer modules mirror `views/` | One place per area for view and contract |

## Rules consulted

- `AGENTS.md`, `CLAUDE.md`, `specs/README.md`
- `backend/.ai/backend-conventions.md` (keep serializers, views and URLs explicit)
