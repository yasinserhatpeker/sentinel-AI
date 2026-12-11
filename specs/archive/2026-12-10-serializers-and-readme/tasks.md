---
slug: serializers-and-readme
title: Split the API serializers by area and point the README at the detailed docs
author: Yasin Serhat Peker
area: platform
status: done
created: 2026-12-10 19:32
updated: 2026-12-10 20:15
---

# Tasks — Split the API serializers by area and point the README at the detailed docs

## Phase 0 — Probe and gates

- [x] Read applicable rules and the current serializer, view and README layout.
- [x] Record all blocking decisions in `design.md`.
- [x] Record verification baselines: test ids, URL resolver dump, AST of every top-level
  statement in `serializers.py`.

## Phase 1 — Implement

- [x] Split `serializers.py` into `serializers/` per the design table (AST script).
- [x] Rewrite the imports in the seven view modules.
- [x] README: command table → link; backfill example → `docs/telemetry/feature-pipeline.md`;
  fix both `demo.*` imports.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Same 307 test ids pass | `auto:test` | `manage.py test sentinel --settings=config.test_settings -v 2 --parallel 1` in a disposable `sentinel-ai-api` container: Ran 307, OK; the 307 test ids equal the baseline at `34c506c`, 2026-12-10 |
| Every class and constant moved with an identical body | `auto:check` | AST dump of all 29 top-level names (24 classes, 5 constants) before and after: identical, except the relative import depth inside `EnvironmentField.to_internal_value` (`.workspaces.scope` → `..workspaces.scope`), 2026-12-10 |
| `manage.py check` and URL resolver dump unchanged | `auto:check` | `manage.py check`: no issues; every URL pattern with its view class, and the field names of every serializer class the views use (22), identical to the baseline, 2026-12-10 |
| No `demo.<module>` import in README or docs | `auto:check` | grep for `demo.<module>` in `README.md` and `docs/` outside `docs/history/`: 0 matches, 2026-12-10 |
| README links the full command catalogue | `auto:check` | README links `backend/sentinel/management/commands/README.md`; `comm` of the command files and the catalogue rows: no command missing, 2026-12-10 |
| Corrected backfill example runs | `manual:api` | In the live `api` container, read-only: the corrected imports (`sentinel.models`, `sentinel.telemetry_pipeline.backfill_feature_windows`, `sentinel.tasks.backfill_telemetry_features`) resolve and the example's range query returns the first aggregate window (2026-10-27 10:07 UTC). The rebuild itself was not run, because it rewrites feature windows in the live database, 2026-12-10 |
| CI green | `auto:check` | PR #73 (`e267a96`): `backend`, `frontend`, `runtime-smoke` pass, 2026-12-10 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: serializers-and-readme`.

- After merge (`a1f0487`): `api` rebuilt; `rename_demo_app` no-op, no model changes;
  read-only API smoke 200 (services, overview, incidents, incident detail); live
  ingestion keeps working through the moved serializers (`POST /api/telemetry/v1/` 202,
  `POST /api/otlp/v1/metrics` and `/traces` 200), 2026-12-10.
- Commit trailer: `e267a96` carries `Spec: serializers-and-readme`.
