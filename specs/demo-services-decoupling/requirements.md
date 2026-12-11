---
slug: demo-services-decoupling
title: Move the demo microservices out of the product and connect them through public contracts
author: Yasin Serhat Peker
area: platform
status: active
verification: full
created: 2026-12-11 11:55
updated: 2026-12-11 20:40
branches: feature/demo-services-decoupling → core-development
---

# Move the demo microservices out of the product and connect them through public contracts

## Problem

SentinelAI learns from the five demo services (orders-api, payments-api, inventory-api,
notifications-api, reporting-worker), and the product code knows them by name. A second
microservice system cannot be monitored the same way, because the coupling sits in the
product itself:

| Coupling | Where |
|---|---|
| Service URLs for fault control | `backend/sentinel/faults/orchestration.py` `SERVICE_URLS` |
| Allowed fault targets | `backend/sentinel/serializers/faults.py` (fixed `ChoiceField`) |
| Queue and task faults only on `reporting-worker` | `faults/orchestration.py` |
| Service dependency graph used in **model features** | `telemetry_pipeline/schema.py` `SERVICE_DEPENDENCIES` → `features.py` |
| Dependency list in the overview response | `views/overview.py` (literal list) |
| Telemetry and fault signatures derived from SentinelAI's own `DJANGO_SECRET_KEY` | `auth/machine_auth.py`, `demo-services/common/telemetry.py`, `control.py`; compose passes the secret to every demo container |
| A demo order endpoint, model and task inside the product | `models/orders.py`, `views/orders.py`, `tasks.generate_order_report`, `/api/orders/` |
| Fixed service names and descriptions in the dashboard | `frontend/src/telemetry/service-view.ts`, `experiments/demo-activity.ts`, `stores/scope.ts` |
| Service names in commands | `verify_fault_experiments`, `model_data_growth` |
| The demo stack, workload and their databases in the product compose file and the backend CI job | `docker-compose.yml`, `.github/workflows/ci.yml` |

## Goal

A customer who buys SentinelAI connects their own system **without giving SentinelAI their
code**. They do not upload a file or a folder. They create a project, copy one key, and add a
few lines to their own `.env` (or collector configuration):
`OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer snt_…`,
`OTEL_SERVICE_NAME`. Their services then appear in the dashboard and SentinelAI learns from
them.

The demo microservices move to **their own git repository** and connect in exactly the same
way: their `.env` holds a key of the demo workspace. Model training keeps learning from them;
the product holds no demo code. The product talks to any monitored system through the same
documented contracts:
- OTLP or the ingestion APIs with a workspace key, for telemetry;
- a declared service map, for dependencies;
- an optional fault agent contract, for demo experiments only.

## Customer data boundary (user requirement, 2026-12-11)

- **SentinelAI never sees customer code.** There is no upload of code, files, folders or repositories,
  and no repository or source-code access. Only telemetry produced by the running application reaches
  SentinelAI.
- **Telemetry is reduced to an allow-list before it is stored.** Kept:
  - names: service, environment, instance, version;
  - HTTP method, a bounded route label and the status class;
  - durations and counts;
  - database system name;
  - trace IDs for correlation.

  Never stored:
  - source paths, function names or line numbers (`code.*`);
  - exception messages or stack traces;
  - log bodies;
  - SQL or query text, full URLs or query strings;
  - request or response headers and bodies;
  - user identifiers, emails or IP addresses.

  This holds even when a customer's collector does not redact, because the server applies its own
  allow-list.
- **The database holds only what the service needs:**
  - account essentials (name, email, a Django password hash, never the password);
  - project data;
  - ingestion keys and invitation tokens as hashes only;
  - the reduced telemetry above, for the retention period;
  - derived features, model scores, incidents and the audit trail (no secrets).

  Anything else needs a spec decision first.
- **Documented.** `docs/security/data-inventory.md` lists every stored table and field, its purpose
  and its retention, and states plainly what SentinelAI never receives.

## Scope

**In:**
- **Separate repository** (decided 2026-12-11). `demo-services/` and `workload/` move, with
  their history (`git filter-repo` or subtree split), to a new repository, working name
  `sentinel-demo-shop`. It gets its own compose file, `.env.example`, README, tests and CI.
  This repository then no longer contains, imports, names or builds them.
- **Connection by key** (decided 2026-12-11). The demo `.env` holds `SENTINEL_URL`,
  `SENTINEL_INGEST_KEY=snt_…` (a demo workspace key) and, for experiments only,
  `FAULT_CONTROL_SECRET`. Demo services send OTLP and their queue observations with that key,
  like any customer. They no longer receive `DJANGO_SECRET_KEY`.
- **Learning continues.** Data sent with the demo workspace key lands in the demo workspace with
  the same IDs as today (`_tenant_workspace` keeps demo IDs). Training, detection and the
  evaluation read the same rows; no model change and no retraining.
- **Customer onboarding by environment variables only.** The existing Setup page flow (project,
  key, `.env` or collector snippet) is the documented path. Verify it end to end with a minimal
  example service in a new workspace. Close the gaps found, for example dependencies (service
  map) and the first-data state.
- **Service map:** dependencies are workspace data (service, depends on), declared through an
  API and a file loaded by a command. Model features and the overview read the workspace's
  map instead of `SERVICE_DEPENDENCIES`. The demo workspace is seeded with today's four edges,
  so demo features stay identical.
- **Fault agent contract:** fault targets are workspace data (service, control URL, supported
  fault types), registered only for demo workspaces. Requests are signed with a dedicated
  per-target secret, not `DJANGO_SECRET_KEY`. The protocol (`sentinelai-fault-control-v1`)
  is documented so another system can implement it.
- Remove the demo order endpoint, model, serializer, task and their tests from the product.
- **Dashboard:** service list, default service and descriptions come from the API (service map
  plus an optional description per service); no service name is hard-coded in `frontend/src`.
- Commands that list services read them from the workspace.
- **Docs:** "Connect your own microservices" guide (OTLP collector, key, service map, optional
  fault agent), and the demo README.
- A check that keeps it this way: a test fails when a demo service name appears in product code
  outside fixtures.
- **Data boundary enforcement:**
  - tests send OTLP spans and metrics full of forbidden attributes (`code.filepath`,
    `exception.stacktrace`, `exception.message`, `db.query.text`, `url.full`, headers, `user.email`,
    `client.address`, span events, a long route with IDs) and assert none of them reaches any stored
    row;
  - the direct ingestion API's free `dimensions` keys become an allow-list;
  - a test inspects every model field and fails when a new free-text or JSON field appears without
    an entry in the data inventory;
  - the data inventory document is written.

**Out:**
- Learning dependencies automatically from traces. That is a follow-up; this spec only makes the
  map data instead of code.
- Fault injection against non-demo systems (still refused by default).
- Retraining or changing the active models.
- Uploading customer code, files or folders: never needed and not offered.
- Publishing the demo repository: it is created private; making it public is the user's call.

**Existing behaviour preserved:**
- The demo stack still starts with one command (`docker compose up` in the demo repository, with
  SentinelAI running) and produces the same services, workload and faults.
- Feature values for the demo services are byte-for-byte equal before and after; the active
  models keep working without retraining.
- The holdout and final evaluation results stay comparable: the protocol commit is not affected.
- Fault experiments, recovery and ground-truth windows behave as today in the demo workspace.

## Acceptance criteria

- [ ] No file under `backend/sentinel` (outside `tests/fixtures`) or `frontend/src` contains a
      demo service name; a test enforces it → `auto:test`
- [ ] Demo containers have no `DJANGO_SECRET_KEY`; telemetry is accepted with the demo
      workspace key; the old HMAC principal is removed → `auto:test` + `manual:api`
- [ ] Feature rows recomputed for a recorded demo window equal those from the current code → `auto:test`
- [ ] Service map API: workspace-scoped, role-checked (`owner`/`admin` write), audited, bounded
      (max services and edges, name format), cycles allowed but self-edges refused → `auto:test`
- [ ] Fault targets: registered only in demo workspaces; signed with the per-target secret; an
      unregistered service or fault type is refused → `auto:test`
- [ ] A minimal example service, configured only through `.env` with a new workspace's key, appears
      in that workspace's dashboard with no product code change and no file upload → `manual:ui`
- [ ] This repository contains no `demo-services/` or `workload/`, and `docker-compose.yml` defines
      only the product (database, Redis, collector, API, worker, beat, frontend) → `auto:check`
- [ ] The demo repository starts with one command against a running SentinelAI; workload data
      reaches the demo workspace and a fault experiment runs end to end → `manual:ui`
- [ ] Feature rows and model scores for the demo continue after the switch without retraining → `manual:api`
- [ ] Forbidden OTLP attributes, span events and log bodies are not stored anywhere → `auto:test`
- [ ] Direct-ingestion `dimensions` accept only allow-listed keys → `auto:test`
- [ ] Every model field is listed in `docs/security/data-inventory.md`; a new unlisted field fails a test → `auto:test`
- [ ] No endpoint accepts code, files, folders or archives from a customer → `auto:test`
- [ ] Backend, frontend, demo and `runtime-smoke` CI checks pass → `auto:check`

## Affected areas

| Area | Planned change |
|---|---|
| Demo repository (new) | `demo-services/` + `workload/` with history; compose, `.env.example`, README, tests, CI |
| Backend auth | remove the `DJANGO_SECRET_KEY`-derived telemetry principal |
| Backend models | new `ServiceDependency`, `FaultTarget` (and optional service description); remove `Order` |
| Backend features | read dependencies per workspace |
| Backend faults | targets from data; per-target secret |
| Frontend | service descriptions and defaults from the API |
| Compose and CI | the product compose file defines only the product; `runtime-smoke` checks the product alone; demo tests move to the demo repository |
| Backend ingestion | allow-list tests for OTLP; `dimensions` key allow-list |
| Docs | integration guide, demo README, operator notes, `docs/security/data-inventory.md` |

## Decisions

1. **Where the demo lives:** its own git repository (user, 2026-12-11).
2. **How the demo authenticates:** a demo workspace key in the demo repository's `.env` (user, 2026-12-11).

## Answers (user approval, 2026-12-11)

1. Repository: private `yasinserhatpeker/sentinel-demo-shop`; created by the user or with explicit approval at Phase 2.
2. Service descriptions: optional `description` on the service-map entry.
3. Timing: code now on a branch; the live stack switches only after the holdout and frozen evaluation runs.
4. Local connection: both compose projects join an external `sentinel` Docker network.
5. The direct-ingestion `dimensions` field becomes a fixed key allow-list (user confirmed).
