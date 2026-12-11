---
slug: demo-services-decoupling
title: Move the demo microservices out of the product and connect them through public contracts
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-11 11:55
updated: 2026-12-11 13:10
---

# Tasks — Move the demo microservices out of the product

## Phase 0 — Probe and gates

- [x] Map every product reference to the demo services (requirements, Problem table).
- [x] Decide the demo location (own repository) and its authentication (`.env` key) — user, 2026-12-11.
- [x] Answer the remaining open questions; confirm the gates in `design.md` (user approval, 2026-12-11).
- [ ] Check what a brand-new customer workspace sees before and after its first data (scores, models, empty states).
- [ ] Record baselines: backend, frontend and demo suites; a recorded demo feature window for the equality test.

## Working order (user, 2026-12-11)

Step by step, each step reviewed before the next:
1. Finish PR 1 (backend contracts): the remaining items below, then commit and PR.
2. Dashboard reads services and fault targets from the API (small PR).
3. Demo repository and the switch (Phase 2), after the holdout and frozen evaluation runs.

## Phase 1 — Backend contracts (PR 1, stack unchanged)

- [x] `ServiceDependency` (+ description), API, `load_service_map`, audit; features and the overview read the map; feature-equality test.
- [x] `FaultTarget`, per-target secret, demo-only registration; orchestration and serializer read targets.
- [x] Demo workspace bootstrap: ingestion key, service map, fault targets (`bootstrap_demo`).
- [x] Commands read services from the workspace (`local_services()`); `verify_fault_experiments` moves to the demo repository in Phase 2.
- [x] Remove `Order` endpoint, model, serializer, task and tests.
- [x] Dashboard: descriptions (service map), default service (first discovered) and fault choices (declared targets) from the API; unused demo traffic helper and its dev proxies removed; a test keeps demo service names out of `frontend/src` (2026-12-11).

- [x] Data boundary: OTLP forbidden-attribute tests; `dimensions` key allow-list (from current senders); model-field inventory test; no-upload test.
- [x] `docs/security/data-inventory.md`: every table and field, purpose, retention; what SentinelAI never receives.

Notes (2026-12-11): the service map also drives incident correlation and the analysis context (they had their own copy of the chain). Fault requests are signed with `SENTINEL_FAULT_CONTROL_SECRET` from the environment (no secret in the database). Refresh-token text is no longer stored and expired records are purged daily. The API is JSON-only. Before switching the live stack: add `SENTINEL_FAULT_CONTROL_SECRET` to `.env`, then run `load_service_map demo` and `load_fault_targets` with the demo files, then regenerate migrations locally (new: ServiceMapEntry, FaultTarget; removed: Order).
Working-order step 2 done on `feature/dashboard-service-map` (stacked on PR 1). The demo map's descriptions are Turkish, as the dashboard showed them; a description is shown as its owner wrote it, in one language.

## Phase 2 — Demo repository (PR 2 here + the new repository)

- [ ] Create the private repository (user action or approved); split `demo-services/` and `workload/` with history.
- [ ] Demo repository: `compose.yaml`, `.env.example`, external `sentinel` network, map and target files, README, tests, CI.
- [ ] Demo services send with `SENTINEL_INGEST_KEY`; remove `DJANGO_SECRET_KEY` from them; remove the HMAC principal here.
- [ ] Remove `demo-services/` and `workload/` from this repository; product compose defines only the product; `runtime-smoke` checks the product; demo tests leave the backend CI job.
- [ ] Guard test: no demo service name in product code.
- [ ] Docs: "Connect your own microservices" guide; demo README; operator notes.
- [ ] Minimal example service configured only through `.env` with a new workspace key (manual check of the customer path).

## Phase 3 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Data boundary: forbidden OTLP attributes never stored; `dimensions` allow-list; no uploads | `auto:test` | `sentinel.tests.ingestion.test_data_boundary`, 2026-12-11 |
| Every model field inventoried | `auto:test` | `sentinel.tests.platform.test_data_inventory`, 2026-12-11 |
| Refresh-token text never stored; expired records purged | `auto:test` | `sentinel.tests.auth.test_token_storage`, 2026-12-11 |
| Service map rules, API, roles, audit, per project | `auto:test` | `sentinel.tests.workspaces.test_service_map`, 2026-12-11 |
| Demo features and incidents unchanged with the map | `auto:test` | feature, overview and incident suites pass with only the demo map seeded, 2026-12-11 |
| Fault targets: demo only, local URLs, env-secret signature | `auto:test` | `sentinel.tests.faults.test_fault_targets`, 2026-12-11 |
| `bootstrap_demo` | `auto:test` | `sentinel.tests.workspaces.test_bootstrap_demo`, 2026-12-11 |
| Dashboard names no monitored system | `auto:test` | `frontend/tests/workspace/no-monitored-system-names.test.ts`; frontend 164 OK, `vue-tsc` clean, 2026-12-11 |
| Suites (PR 1) | `auto:check` | backend 378 OK; demo-services 15 OK; frontend 166 OK, `vue-tsc` clean, 2026-12-11; CI pending |

- [ ] Switch the live stack only after the holdout and frozen evaluation runs.
- [ ] Confirm the commit trailer uses `Spec: demo-services-decoupling`.
