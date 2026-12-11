---
slug: demo-services-decoupling
title: Move the demo microservices out of the product and connect them through public contracts
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-12-11 11:55
updated: 2026-12-11 20:40
---

# Design — Move the demo microservices out of the product

## Approach

SentinelAI exposes three contracts, and the demo shop uses only these:

1. **Telemetry in.** OTLP through the collector, plus the existing ingestion APIs (telemetry,
   technical evidence, deployments). Both are authenticated with a workspace ingestion key.
   The queue observations the demo workers send directly use the same key.
2. **Service map.** `GET/PUT /api/workspaces/v1/service-map/` holds a list of
   `{service, description?, depends_on[]}`. `manage.py load_service_map <workspace> <file.json>`
   loads it from a file. The demo ships `service-map.json` with today's four edges.
   `features._dependency_services(service, direction)` reads the active workspace's map;
   the result is cached per feature run.
3. **Fault agent (demo only).** A `FaultTarget` holds workspace, service, `control_url`,
   `fault_types`, `secret_hash` and an encrypted or env-referenced secret (open: see the gates
   below). Orchestration signs `sentinelai-fault-control-v1.<ts>.<body>` with the target's
   secret. Registration refuses non-demo workspaces. The serializer validates the service and the
   fault type against the targets.

The demo shop moves, with its history, to its own repository (`sentinel-demo-shop`). It contains:
- `compose.yaml`: services, workers, databases, workload, and its own OpenTelemetry Collector or
  plain OTLP exporters;
- `.env.example`, `service-map.json`, `fault-targets.json`, a README, tests and CI.

The demo's `.env` holds `SENTINEL_URL`, `SENTINEL_INGEST_KEY=snt_…` and `FAULT_CONTROL_SECRET`.
`manage.py bootstrap_demo` (in SentinelAI) issues a demo workspace key, loads the service map,
registers the fault targets and prints the values once, for the operator to paste into the
demo `.env`. That is the same onboarding a customer does, plus the demo-only fault targets.

Locally, both compose projects join an external Docker network `sentinel`, so the
SentinelAI API can reach the demo's fault-control endpoints and the demo can reach the
collector. SentinelAI's `docker-compose.yml` defines only the product. The product's
`runtime-smoke` CI checks the product alone, and the demo repository's CI checks the demo
against a SentinelAI image.

**Customer path.** It is unchanged and documented as the main path:
1. Create a project and a key (Setup page).
2. Add the variables to the customer's own `.env` or collector configuration.
3. Optionally upload a service map.

No code, file or folder leaves the customer.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope: the service map and fault targets are workspace-owned rows, deleted with the workspace.
  Dropping `Order` removes demo-only data.
- Migration required: yes (new models, removed model). Generated locally, never committed.

### Authentication and query visibility

- Status: `confirmed`
- Telemetry: workspace key only; the `DJANGO_SECRET_KEY` HMAC principal is removed.
- Service map: read by members; written by `owner`/`admin` (new action `service_map.manage`).
  Fault targets: superuser only.
- Denial: `403 workspace_role_forbidden`; another workspace's rows return 404.

### Mutation, audit and logging

- Status: `confirmed`
- Service-map and fault-target changes are audited (`service_map.changed`, `fault.target_registered`)
  with counts, never secrets.

### Telemetry contract and privacy

- Status: `confirmed`
- Customer data boundary: no code, files or repositories; the server-side allow-list in
  `ingestion/otlp.py` is the guarantee (the collector redaction is defence in depth only). Direct
  ingestion `dimensions` move from "any 10 keys" to an allow-list (`route`, `method`, `status_class`,
  `queue`, `task`, `outcome`, `db_system`; final list fixed in Phase 0 from current senders).
  Deployment `description` (160 characters, written by the customer) stays as a release note; the
  inventory states it.
- No schema change to telemetry. Service map bounds: at most 200 services and 1000 edges; names
  match the existing service-name pattern.
- No external egress.

### Operational safety

- Status: `confirmed`
- Fault targets exist only in demo workspaces; a control URL must resolve to the compose network
  or localhost unless `FAULT_TARGET_ALLOW_REMOTE` is set.
- Rollback: the previous release still has its hard-coded lists and the in-repo demo; check out
  the previous tag of both repositories together.
- Learning continuity: the switch keeps the demo workspace and its IDs. A feature-equality test and
  a live check after the switch confirm that scores continue.

## Probe findings

- `faults/orchestration.py` — `SERVICE_URLS` and the reporting-worker-only rules for queue and task faults.
- `telemetry_pipeline/schema.py` — `SERVICE_DEPENDENCIES` is global; non-demo services get empty
  dependency features today.
- `auth/machine_auth.py` — `DemoTelemetryTokenAuthentication` signs with `settings.SECRET_KEY`;
  every demo container gets `DJANGO_SECRET_KEY`.
- `views/orders.py` — used only by its own tests (`tests/platform/test_orders.py`, plus
  references in the operator-access and workspace tests).
- `frontend/src/telemetry/service-view.ts` — fixed descriptions for the five services.
- CI runs the demo tests inside the backend job.

## Rejected alternatives

| Option | Why not |
|---|---|
| Keep the demo in this repository under `examples/` | Rejected by the user (2026-12-11): the demo must live outside the product codebase |
| Customer uploads code or a folder for analysis | SentinelAI never needs source code; telemetry over OTLP with a key is enough, and accepting code adds risk |
| Learn dependencies from traces now | It changes model features and needs its own evaluation; it is a follow-up |
| Keep the demo HMAC with a renamed secret | Still a special path; the workspace key is the contract customers use |

## Impact analysis

- **Changed:** compose layout, demo authentication, feature dependency lookup, fault targets, the
  overview `dependencies` field (from data), dashboard service text.
- **Possibly affected:** model features (guarded by an equality test), runtime-smoke CI, the
  evaluation protocol (the switch happens after the frozen runs).
- **Risk:** medium. Recommendation: land it in two PRs: (1) backend contracts plus demo seeding,
  with the stack unchanged; (2) the folder move, compose and CI.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-11 | Draft opened at the user's request: the product should not depend on the demo codebase | A second microservice system must connect without code changes |
| 2026-12-11 | SentinelAI never receives customer code, files or folders; only reduced telemetry is stored, and every stored field is inventoried | User requirement (security): no code access, no sensitive data beyond what the service needs |
| 2026-12-11 | Demo goes to its own git repository; it connects with a demo workspace key in its `.env` | User decision: a customer connects with a key and never shares code; the demo must use the same path and keep feeding training |
| 2026-12-11 | The workload runner restarts after each bounded run (`restart: unless-stopped`) | Demo traffic stopped when a run ended, so every service showed "Veri gelmiyor" |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`, `AGENTS.md`

## Probe findings (onboarding)

- The Setup page already issues `snt_` keys and shows `.env`, direct (`OTEL_*`) and collector snippets.
- `OtlpIngestKeyAuthentication` already accepts workspace keys at `/api/otlp/v1/traces|metrics`.
- `ingestion/otlp.py` `_tenant_workspace` keeps demo-workspace IDs unchanged, so the demo can switch
  to a key without changing stored IDs.
- Data boundary today: `ingestion/otlp.py` reads only service, environment, instance, version,
  HTTP status, method and route (reduced to a 64-character label), and the database system name. No
  `code.*`, exception, log-body, SQL or URL attribute is read. The collector also deletes URLs, SQL,
  headers and user attributes. The direct API's `dimensions` accept any 10 short keys and values,
  which is the one open gap.
- Stored secrets are hashes only: ingestion keys (`hash_ingestion_secret`), invitation tokens
  (SHA-256), Django passwords; failed sign-in usernames are an HMAC.
- Detection models are workspace-owned; whether a new customer workspace gets scores before it has
  its own trained model is to be checked in Phase 0 and documented.
