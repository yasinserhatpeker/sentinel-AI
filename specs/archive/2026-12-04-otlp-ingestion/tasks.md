---
slug: otlp-ingestion
title: Receive telemetry over OTLP without code changes in the monitored service
author: Yasin Serhat Peker
area: telemetry
status: done
created: 2026-12-04 22:13
updated: 2026-12-05 10:09
---

# Tasks — OTLP ingestion

## Phase 0 — Probe and gates

- [x] Read rules, the current ingest views, authentication, metric names and Collector config.
- [x] Resolve open questions and the two pending gates (2026-12-04).
- [x] Record baselines (2026-12-04): backend `manage.py test demo.tests` 164/164 OK on `main` 28e7300 (isolated Compose project).

## Phase 1 — Implement

- [x] Probe: feature and detector behaviour with no database input (already handled: absent columns are not selected); Docker socket on Docker Desktop (works with API 1.44, root).
- [x] `otlp_ingestion.py`: decode, allowlist, span and metric conversion, limits.
- [x] Bearer-key authentication; views and URLs; 503 without a key.
- [x] Tests: conversion, idempotency, auth, limits, redaction, `partialSuccess`.
- [x] Collector: `docker_stats` receiver, service mapping, processors and `otlphttp/sentinel` exporter; validate.
- [x] Docker Compose: key variable; `notifications-api` on auto-instrumentation; direct sender off.
- [x] `telemetry/README.md` connection guide for any language, with the option table.
- [x] Retire the old `notifications-api` model; start ~4.5 h of demo traffic (2026-12-04 22:38).
- [x] Author decision (22:41): move all demo APIs (orders, payments, inventory, notifications, reporting) to OTLP now; spec text to be updated afterwards. Done 22:42; the four other active models retired; traffic restarted 22:43 for ~4.5 h.
- [ ] Retrain every demo API on OTLP-only windows (notifications-api from 19:31 UTC, the others from 19:42 UTC) and activate them.
- [ ] Fault experiment on `notifications-api`; confirm the incident in the dashboard.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Backend suite incl. 15 OTLP tests | `auto:test` | isolated Compose project, `python manage.py test demo.tests`: 179 tests OK, 2026-12-04 22:28 |
| Conversion, idempotency, container metrics, missing database input, auth, limits, redaction | `auto:test` | `demo.tests.test_otlp_ingestion` (15 tests) in the same run |
| Demo shared library incl. `traceparent` | `auto:test` | `python -m unittest common.test_telemetry common.test_fault` in the `notifications-api` image: 11 tests OK, 2026-12-04 |
| Collector configuration | `auto:build` | `otelcol-contrib validate` (0.141.0): exit 0, 2026-12-04 |
| Compose file | `auto:build` | `docker compose config -q`: OK, 2026-12-04 |
| OTLP path on the local stack | `manual:ui` | 2026-12-04 22:36, local stack rebuilt with the key from `.env`: 30 demo orders → `notifications-api` 28 request events, 30 span evidence records, database spans, container CPU/memory every 30 s; same trace id as upstream services; no `sentinel-*` service ingested. |
| Fault experiment → incident on the OTLP service | `manual:ui` | pending: the active `notifications-api` model was trained on direct-sender values (see design finding) |

- [x] Record every automatic command result.
- [ ] Confirm the commit trailer uses `Spec: otlp-ingestion`.

## Closing note — 2026-12-05

Closed during `codebase-cleanup` with open items. Continued in `otlp-runtime-signals`, which covers the remaining signal and holdout work.

Open when closed:

- With the demo service on OTLP only, its traffic, a fault experiment and the
- Retrain every demo API on OTLP-only windows (notifications-api from 19:31 UTC, the others from 19:42 UTC) and activate them.
- Fault experiment on `notifications-api`; confirm the incident in the dashboard.
- Confirm the commit trailer uses `Spec: otlp-ingestion`.
