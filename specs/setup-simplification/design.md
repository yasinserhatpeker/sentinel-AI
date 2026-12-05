---
slug: setup-simplification
title: A guided Kurulum page that connects services in a few steps, in plain language
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-05 20:54
updated: 2026-12-05 21:03
---

# Design — A guided Kurulum page that connects services in a few steps, in plain language

## Approach

1. **Snippets as pure functions** in `workspace/plan.ts`, each taking the origin and an
   optional fresh secret:
   - `directSnippet(origin, secret?)`: environment variables for the service.
     ```text
     OTEL_SERVICE_NAME=orders-api
     OTEL_EXPORTER_OTLP_ENDPOINT=<origin>/api/otlp
     OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
     OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<secret or ${SENTINEL_INGEST_KEY}>
     OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=production
     OTEL_LOGS_EXPORTER=none
     ```
     The SDK appends `/v1/traces` and `/v1/metrics`, which match the existing routes.
     Logs are off because Sentinel has no log receiver.
   - `composeSnippet(origin)`: a `sentinel-collector` service using the contrib image,
     `env_file: .env` and a mounted config with an OTLP receiver and the
     `otlphttp/sentinel` exporter. Beside it, a one-line `.env` snippet
     `SENTINEL_INGEST_KEY=<secret or placeholder>`.
   - `collectorSnippet(origin)`: unchanged.
2. **Secret handling.** The created secret already lives in a component ref for the
   "copy once" view. The snippets read it from there. It is cleared on unmount and never
   written to storage, the store, a URL or a log.
3. **Live check** in a small composable `connection-check.ts`:
   - It starts when step 2 is copied or "Bağlantıyı kontrol et" is pressed.
   - It calls `workspace.refresh()` every 5 s and diffs `services` by
     `environment/service`.
   - It stops after 10 minutes, on unmount, or when the tab is hidden, and resumes when
     the tab is visible again.
   - Each new pair sends one polite live-region line and one success toast.
4. **Wording.** Copy changes are listed in requirements. A copy test asserts where
   "OpenTelemetry" may appear.
5. **Layout.**
   - The steps use the existing `setup-card` and `dash-section-head` styles.
   - The connection choice is a radio group styled as tabs: arrow keys move between
     choices, one tab stop.
   - "Gelişmiş" is a `<details>` element.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no data is stored or deleted; the page reads the existing project response`
- Migration required: no

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: the signed-in dashboard user reads the selected project through
  the existing endpoint. The live check sends nothing new.
- Denial behaviour: unchanged. A 401 goes through the session refresh, and a 403 shows
  the existing message.

### Mutation, audit and logging

- Status: `not_applicable: no new state-changing path; key creation is unchanged`

### Telemetry contract and privacy

- Status: `confirmed` (approved 2026-12-05)
- Schema/version: unchanged (OTLP/HTTP protobuf at `/api/otlp/v1/*`).
- Decision: the direct mode sends SDK data straight from services to Sentinel
  without a Collector in between. Batching and retry then come from the SDK defaults.
  Body and item caps (1 MiB, 2000 items) stay enforced and fail closed.
- Redaction: the key appears in the shown snippet only while a fresh secret is on the
  page, and only in an environment line.

### Operational safety

- Status: `confirmed`
- Polling is bounded: every 5 s, 10 minutes, paused while hidden. A failed refresh is
  retried at the next tick without stacking. Rollback means reverting the frontend commit.

## Probe findings

- `frontend/src/views/SetupView.vue:101`: the intro says the services send through the
  OpenTelemetry Collector. The steps assume an existing Collector and a separate env step.
- `frontend/src/workspace/plan.ts:52`: `collectorSnippet` exports traces and metrics with
  `${env:SENTINEL_INGEST_KEY}`.
- `backend/demo/urls.py:51-52`: `otlp/v1/traces` and `otlp/v1/metrics` match the SDK's
  default signal paths under `OTEL_EXPORTER_OTLP_ENDPOINT`.
- `backend/demo/otlp_ingestion.py:73`: only `application/x-protobuf` is accepted, with
  identity or gzip encoding. The direct mode therefore sets `http/protobuf`.
- `backend/demo/views/workspaces.py:58-70`: `services[].first_seen_at` is in the project
  response, which is enough for the live check.
- `backend/demo/otlp_ingestion.py:137,153`: a resource without
  `deployment.environment.name` is rejected (`environment_not_allowed`). Tenant projects
  accept `^[a-z][a-z0-9-]{0,31}$`. The snippets therefore always send `production`.
- `backend/demo/models/workspaces.py:98`: the docstring still says the plan limit counts
  these rows. This is stale after `plan-project-limits`.
- "OpenTelemetry" appears in `LandingPage.vue` (4), `SignupPage.vue` (2),
  `FirstSteps.vue` (1) and `SetupView.vue` (1).

## Rejected alternatives

| Option | Why not |
|---|---|
| Put the key inside the Collector YAML | Invariant: secrets belong in the environment, never in config files that get committed |
| An install script (`curl … \| sh`) | Runs code from the network on the user's machine; hard to review and out of scope for the presentation |
| Our own SDK or agent | A new maintained artifact; the standard SDK variables already work |
| Server-sent events for the live check | Needs a new endpoint; bounded polling of an existing one is enough |

## API and data contract

- Endpoint(s): none new. `GET /api/workspaces/v1/current/` is read by the live check.
- Compatibility: `workspace.v1` unchanged.

## Impact analysis

- Changed: Kurulum layout and copy, three public copy strings, snippet helpers.
- Possibly affected: the Sentinel tour step that points at Kurulum, and `FirstSteps` links.
- Risk:
  - Direct mode depends on SDKs honouring the standard variables. Most current SDKs do.
  - Some SDKs default to gRPC, which the protocol line covers.
- Recommendation: build direct mode first and test it with one demo service, then Compose.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-05 | Plain wording, "OpenTelemetry" only where technical readers need it | User request: do not write OpenTelemetry everywhere |
| 2026-12-05 | Key only in an environment line, never in YAML | Secret invariant in `CLAUDE.md` |
| 2026-12-05 | Spec approved: direct default, Compose included, 5 s / 10 min check, direct SDK export accepted | User approval |
| 2026-12-05 | The environment default lives in every snippet, "Gelişmiş" only explains how to change it | Ingestion rejects resources without the attribute |
| 2026-12-05 | Key placeholder is `ANAHTARINIZ`, not `<anahtarınız>` | `<` is a shell redirect and would break a pasted `export` line |
| 2026-12-05 | Copying a connection block starts the live check | The user is about to apply it; a separate press stays available |

## Rules consulted

- `CLAUDE.md`, `specs/README.md`
- `frontend/.ai/README.md`, `frontend/.ai/frontend-ai-rules.md`, `frontend/.ai/project-conventions.md`
