---
slug: deployment-events
title: Deployment events recorded at release time and linked into incident context and timeline
author: Yasin Serhat Peker
area: backend
status: active
verification: full
created: 2026-12-05 20:01
updated: 2026-12-05 20:22
branches: feature/deployment-events
---

# Deployment events recorded at release time and linked into incident context and timeline

## Problem

The milestone "Incident Correlation ve Yapay Zeka Destekli Kök Neden Analizi" asks for
deployment data as part of root cause analysis. Today SentinelAI only sees a deployment
*label*: `deployment_id` on telemetry and technical evidence, and OTLP `service.version`
mapped to the same field. The demo services always send `compose-local`. There is no record
of *when* a version went live, so the incident context cannot say "orders-api was deployed
12 minutes before the incident started", which is the most common question an operator asks.

## Scope

**In:**

- **Contract.** A new versioned ingest contract `deployment.v1` at
  `POST /api/deployments/v1/`. One request carries one to ten events with `event_id` (UUID),
  `deployed_at`, `environment`, `service`, `deployment_id` (the version label, max 96) and
  optional `commit` (hex, 7–40) and `description` (max 160, plain text). Unknown fields fail
  closed. `deployed_at` may not be more than 5 minutes in the future or older than the raw
  telemetry retention.
- **Authentication.** The same classes as technical evidence: a workspace `snt_` key for
  customers, the local machine signature for the demo stack, a browser JWT for developers.
  Every event is stored in the resolved workspace. The service is added to the project's
  service list like other ingestion. Plans do not limit services (see `plan-project-limits`).
- **Storage.** A new `DeploymentEvent(WorkspaceOwned)` model, unique on
  (workspace, event_id). A repeated `event_id` is a duplicate and is reported as such. The
  migration is generated outside the source tree.
- **Demo services.** Each demo service posts one deployment event when its process starts,
  with a version taken from an environment variable (default `demo`). A container restart
  therefore appears as a new deployment.
- **Incident context.** `build_incident_context` adds `deployments`: events of the
  incident's services and their direct dependencies (the existing `DEPENDENCIES` map) with
  `deployed_at` from 60 minutes before `started_at` to the end of the last anomalous window
  (`last_seen_at` + 5 minutes), at most 10, newest
  first. Each carries `evidence_id` `deployment:<pk>`, service, version label,
  `minutes_before_start` and whether the service is a member or a dependency. The context
  version becomes `root-cause-context.v2`; `availability.deployments` is true only when such
  events exist or labels are present as today.
- **LLM prompt.** The redacted prompt receives deployments with the existing service and
  deployment aliases, never commit or description text. The instructions say that a nearby
  deployment is a lead to check, not proof of causation.
- **Interface.** The incident timeline shows "Yeni sürüm yayınlandı · <servis> · <sürüm>"
  rows merged by time, marked as context rather than incident events. The Kurulum page gets
  a short curl example that reads the key from `$SENTINEL_INGEST_KEY`.

**Out:**

- Webhooks from GitHub, GitLab or CI systems, rollback detection, deployment diffing.
- Deriving deployments from OTLP `service.version` changes (see open question 2).
- Changing correlation or detection: deployments do not open, extend or close incidents.

**Existing behaviour preserved:**

- `deployment_references` from telemetry labels stays in the context unchanged.
- Technical evidence, telemetry and OTLP contracts are unchanged.
- Incident correlation v2, auto-resolve and the free-tier limits are unchanged.

## Acceptance criteria

- [ ] Valid batch is stored in the caller's workspace, duplicates are counted, malformed or oversized input fails with 400 → `auto:test`
- [ ] Future and too-old `deployed_at`, unknown fields and a bad commit hash are rejected → `auto:test`
- [ ] A key of workspace A cannot write into workspace B; a dashboard read in B does not see A's events → `auto:test`
- [ ] Incident context lists deployments of member and dependency services inside the 60-minute lookback, capped at 10, and ignores other services and environments → `auto:test`
- [ ] Prompt contains aliased deployments without commit or description, and the instruction about causation → `auto:test`
- [ ] Demo service posts one event on start and fails silently when the API is down → `auto:test`
- [ ] Backend and frontend suites, type check and build pass → `auto:check`
- [ ] After restarting `payments-api` and running a 10-minute fault, the incident timeline shows the deployment and the analysis mentions it as a lead → `manual:ui`
- [ ] Curl example from Kurulum with a real test key is accepted → `manual:api`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/models/telemetry.py` | `DeploymentEvent` model |
| `backend/demo/serializers` / `views/ingestion.py` | `deployment.v1` serializer and ingest view |
| `backend/demo/urls.py` | `deployments/v1/` route |
| `backend/demo/incident_analysis.py` | `deployments` section, context v2, prompt aliasing and instruction |
| `backend/demo/views` incident detail | deployments in the detail payload for the timeline |
| `demo-services/common/telemetry.py` + each service start-up | one deployment event on start |
| `docker-compose.yml` | `DEPLOYMENT_INGEST_URL` and `SERVICE_VERSION` for demo services |
| `frontend/src/components/dashboard/IncidentWorkspace.vue` | timeline deployment rows |
| `frontend` Kurulum page | curl example |
| `docs/incidents/` | deployment context note |

## Resolved questions (approved 2026-12-05)

1. **Lookback window.** 60 minutes before the incident start.
2. **OTLP.** No deployment events are derived from OTLP `service.version` in this spec.
3. **Timeline scope.** Deployments of direct dependency services are shown, marked as
   "bağımlı servis".
