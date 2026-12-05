---
slug: deployment-events
title: Deployment events recorded at release time and linked into incident context and timeline
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-05 20:01
updated: 2026-12-05 20:22
---

# Tasks — Deployment events recorded at release time and linked into incident context and timeline

## Phase 0 — Probe and gates

- [x] Read technical evidence ingest, incident context, OTLP mapping, demo publishers and the timeline.
- [x] Confirm the blocking decisions in `design.md` (approved 2026-12-05).
- [x] Resolve open questions 1–3 (approved 2026-12-05).
- [x] Record verification baselines (backend 234 tests, frontend 109 tests and build).

## Phase 1 — Implement

- [x] `DeploymentEvent` model; note the migration for local generation.
- [x] `deployment.v1` serializer, ingest view, route and contract doc.
- [x] Retention task covers deployment events.
- [x] Context v2 `deployments`, prompt v3 aliasing and causation sentence.
- [x] Deployments in the incident detail payload.
- [x] Demo service start-up publisher and compose variables.
- [x] Backend tests for every acceptance criterion marked `auto:test`.
- [x] Timeline rows and the Kurulum curl example.
- [x] Take a database dump, rebuild, run the manual checks.

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Ingest, duplicates, malformed input | `auto:test` | `test_demo_release_is_stored_once_and_repeats_are_duplicates`, `test_malformed_releases_fail_closed` pass, 2026-12-05 |
| Timestamp, unknown field and commit rules | `auto:test` | `test_malformed_releases_fail_closed` (future, too old, unknown field, bad hash, long description, bad label, 11 events, wrong schema, extra top-level field, duplicate ID in batch, no credentials) passes, 2026-12-05 |
| Workspace isolation | `auto:test` | `test_workspace_key_writes_into_its_own_workspace_only`, `test_member_of_another_workspace_cannot_read_demo_releases` pass, 2026-12-05 |
| Context window, dependencies, cap | `auto:test` | `test_context_lists_member_and_dependency_releases_inside_the_lookback`, `test_context_keeps_the_ten_newest_releases`, `test_context_without_releases_keeps_availability_false`, `test_incident_detail_carries_the_releases` pass, 2026-12-05 |
| Prompt aliasing and causation sentence | `auto:test` | `test_prompt_gets_aliased_releases_without_commit_or_description` passes, 2026-12-05 |
| Retention | `auto:test` | `test_retention_removes_expired_releases` passes, 2026-12-05 |
| Demo publisher | `auto:test` | `common.test_telemetry.DeploymentPublisherTests` (one release, five tries with one event ID, nothing without configuration) passes, 7 tests OK, 2026-12-05 |
| Suites and build | `auto:check` | Backend 244 tests OK; frontend 111 passed; `vue-tsc` clean; `vite build` OK, 2026-12-05 |
| Migration | `manual:api` | Dump `sentinel-before-deployment-events-20261205-2008.dump` (103 MB, 30 tables) taken first. The API generated `demo.0011_deploymentevent` in the runtime volume and applied it; nothing was written to the source tree, 2026-12-05 |
| Demo start-up releases | `manual:api` | After rebuilding the demo services each of the five servers stored exactly one `demo` release and no worker did; restarting `payments-api` added a second one, 2026-12-05 |
| Kurulum curl | `manual:api` | The page's command, run with a temporary key of the test project `proje-deneme-magaza` read from the environment and never printed, answered 202 `accepted: 1`; the release landed in that project and not in the demo; the key was revoked right after, 2026-12-05 |
| Kurulum page | `manual:ui` | "Sürüm yayınlarını bildirin" shows under the collector snippet; the long command first widened the page to 1944 px, fixed so it scrolls inside its block (page 1024 px), 2026-12-05 |
| Timeline and analysis | `manual:ui` | After the rebuild and a payments-api restart, the open orders-api incident (20:05) lists four "Yeni sürüm yayınlandı" rows by time, inventory-api marked "bağımlı servis". The first live look found releases inside the last anomalous window left out, so the bound became `last_seen_at` + 5 minutes. "Sentinel incelesin" completed with Gemini on `root-cause-context.v2` and `root-cause-prompt.v3`, cited two deployment records and suggested reviewing the payments-api release without calling it the cause, 2026-12-05. A release placed well before an incident start was not run live; the 8 Dec rehearsal can cover it |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: deployment-events`.
