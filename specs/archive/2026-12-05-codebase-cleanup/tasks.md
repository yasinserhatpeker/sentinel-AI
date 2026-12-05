---
slug: codebase-cleanup
title: Clean up and reorganise the repository so a reader can follow it
author: Yasin Serhat Peker
area: platform
status: done
created: 2026-12-05 09:56
updated: 2026-12-05 12:22
---

# Tasks — Clean up and reorganise the repository so a reader can follow it

## Phase 0 — Probe and gates

- [x] Read applicable rules and scan the repository.
- [x] Resolve open questions 1–5.
- [x] Record verification baselines (test counts, build, `makemigrations --check`).

## Phase 1 — Implement

- [x] Docs grouped into guides, telemetry, detection, incidents, project and history, with an index in `docs/README.md`.
- [x] 23 old specs archived; those with open items carry a dated closing note.
- [x] Dead files and code removed with proof.
- [x] Backend modules split into packages.
- [x] Frontend grouped by area, CSS split.
- [x] One agent rules file, README rewritten.

## Phase 2 — Verification record

Baseline (2026-12-05, `main` 700060c): backend 185 tests OK, frontend 90 tests OK,
`makemigrations --check --dry-run` in the running API reports "No changes detected".

| Criterion | Tag | Evidence |
|---|---|---|
| Phase 1 (docs, specs) | `manual:review` | Only Markdown and `.jsonl` moved; no relative link under `docs/` or `README.md` is broken (checked by script), 2026-12-05 |
| Phase 2 (dead code) | `automatic` | Backend 176 tests OK (185 minus 9 removed tests for removed commands); frontend 89 tests OK (90 minus the removed quality-helper test), build OK (`npm run build` runs `vue-tsc --noEmit` first); `ruff --select F401` clean; `docker compose config -q` OK; `models.py` unchanged and `makemigrations --check --dry-run` reports "No changes detected", 2026-12-05 |
| Phase 3 (backend packages) | `automatic` | `makemigrations --check` with migrations generated from the previous commit's models reports "No changes detected in app 'demo'"; backend 176 tests OK; `manage.py check` no issues; `ruff --select F,E9` clean except one pre-existing unused test variable; `demo/tasks.py` only changed one import line, so Celery task names stay `demo.tasks.*`, 2026-12-05 |
| Phase 4 (frontend layout) | `automatic` + `manual:review` | Components moved to `public/` (landing, contact, theme, language), `shared/` (sign-in veil, skeleton, owl mark) and `dashboard/`; imports rewritten by script. `styles.css` is now an ordered entry over `styles/tokens, base, app, public, dashboard.css`, cut at section borders without reordering: the built CSS is byte-identical to the build before the split (120655 bytes, `cmp`). 89 tests OK (copy test now scans `dashboard/` and `shared/`), build OK including `vue-tsc --noEmit`. Landing, sign-in and contact pages checked in the browser; dashboard screens need an operator sign-in and were covered by the identical CSS and the build, 2026-12-05 |
| Unused CSS rules | `automatic` + `manual:review` | 222 selectors whose class no `.vue`, `.ts` or `index.html` file can produce were removed by script, plus the unused `refresh-pulse` animation; Vue transition classes and classes built from template strings counted as used. 83 classes gone (old `portal-*`, `fault-*`, `anomaly-*`, `login-panel`, `notice`, `summary-grid` and similar). Built CSS 120655 → 102804 bytes; every rule block of the new build exists verbatim in the old one except two selector lists that only lost unused members. 89 tests and build OK. Sign-in, landing and contact pages match the earlier screenshots, 2026-12-05 |
| Phase 5 (root and docs) | `manual:review` | `AGENTS.md` is a short pointer to `CLAUDE.md` (title fixed to `CLAUDE.md`); `.ai/README.md` files and the AI guide point to `CLAUDE.md`. README rewritten with an architecture diagram, a repository map, the five dashboard screens, the eight current management commands and the eight fault types, checked against the code. Stale docs fixed: removed dashboard record buttons replaced by the workload runner, raw retention now `RAW_TELEMETRY_RETENTION_DAYS` (default 3 days). Backend OpenTelemetry names `sentinel-demo-*` renamed to `sentinel-api`, `sentinel-worker`, `sentinel-beat` (default `sentinel-backend`); the collector still drops them through its `^sentinel-` filter. No broken relative link in 39 Markdown files; `docker compose config -q` OK, 2026-12-05 |
| Demo service tests | `auto:test` | `python -m unittest common.test_fault common.test_telemetry` in a fresh `orders-api` image: 11 tests OK; `manage.py test reporting` in a fresh `reporting-celery` image with its database: 3 tests OK, 2026-12-05 |
| Stack healthy | `auto:check` | After the rebuild on `main` d2242b7: `docker compose ps` shows `api`, all demo APIs and databases healthy; `/health` 200, 2026-12-05 |
| Dashboard screens | `manual:ui` | Signed-in browser check of Ana sayfa, Genel durum, Servisler, Olaylar and Deneyler: every screen renders with live data and no new console error, 2026-12-05 |
| OTLP feature windows | `manual:api` | Feature windows of the last 6 hours: orders-api, inventory-api, payments-api and reporting-worker 135 each, notifications-api 165; every service has windows with non-null `cpu_average` and `memory_average_mb`, 2026-12-05 |
| README and specs | `manual:review` | README reviewed and merged by the user in PR #35. 23 finished specs archived; `otlp-runtime-signals` stays active because its retraining and holdout run is still planned (after 2026-12-08), 2026-12-05 |

### Removed items

| Item | Proof of no use |
|---|---|
| `tools/run_candidate_fault_holdout.py`, `tools/run_candidate_fault_holdout_round2.py`, `tools/finalize_candidate_fault_holdout_round2.py` | One-off holdout scripts; `grep` finds no reference in code, compose, docs or specs; `run_full_fault_holdout` replaces them |
| `backfill_corrected_queue_features` command | No caller; `materialize_corrected_queue_window` it wrapped stays, used by the feature pipeline |
| `compare_model_feature_variants`, `compare_controlled_model_transition` commands and their tests | One-off studies; results kept in `docs/history/`; no caller |
| `model_feature_audit` command and its test | One-off audit; result kept in `docs/history/`; no caller |
| `backfill_incidents` command, its test and the doc snippet | One-off backfill; the periodic Celery task calls `correlate_window` directly |
| `monitor_local_telemetry`, `repair_local_telemetry_gaps` commands and the monitor test | No caller; `repair_report` lives in `demo/telemetry_recovery.py` and stays, used by the Celery recovery task |
| `frontend/src/components/SelectField.vue` | Imported nowhere |
| `frontend/src/components/TelemetryQuality.vue`, `getTelemetryQuality`, `TelemetryQualityRange`, `TelemetryQualityResponse` and `telemetry/service.test.ts` | Component imported nowhere; the helper and types were only used by it and that test. The backend quality endpoint stays |
| Unused import `MODEL_FEATURE_NAMES` in `demo/detection/sequences.py` | `ruff --select F401` |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: codebase-cleanup`.
