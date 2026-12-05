---
slug: setup-simplification
title: A guided Kurulum page that connects services in a few steps, in plain language
author: Yasin Serhat Peker
area: frontend
status: active
verification: full
created: 2026-12-05 20:54
updated: 2026-12-05 21:03
branches: feature/setup-simplification
---

# A guided Kurulum page that connects services in a few steps, in plain language

## Problem

The Kurulum page assumes the reader already runs an OpenTelemetry Collector. It asks
them to put the key in an environment variable, merge an exporter into their pipelines
and set `deployment.environment.name`, all before they see any result. Readers who do
not know the Collector have no path, and nothing tells them when the connection works.
"OpenTelemetry" also appears on eight screens, where most readers only need "connect
your services".

## Scope

**In:**

- **Plain wording.** Landing, signup, first steps and the Kurulum intro say "connect your
  services" and "no code changes". "OpenTelemetry" stays in one FAQ answer, the Kurulum
  technical tabs and docs, where technical readers look for it. The landing feature
  "OpenTelemetry ile kurulum" becomes "Kod değiştirmeden kurulum".
- **Guided steps on Kurulum.** The page becomes three numbered steps:
  1. **Anahtar oluşturun.** Unchanged key creation. The new secret stays visible in this
     step until the page is left, so step 2 can use it.
  2. **Servislerinizi bağlayın.** A choice of how the services run:
     - **Doğrudan** (default): environment variables for the services themselves. No
       Collector is needed.
     - **Docker Compose**: a ready `sentinel-collector` service block plus its config.
     - **Mevcut Collector**: today's exporter snippet.
     Each choice shows one snippet and one copy button. While a new secret is on screen,
     the line that sets the key carries it, so one copy is enough. The snippet never puts
     the key in a config file. It stays in an environment variable or a `.env` line.
  3. **Bağlantıyı kontrol edin.** A live check reads the project every 5 seconds for up
     to 10 minutes. It shows "İlk ölçüm bekleniyor…", then each new service as
     "orders-api bağlandı" with a toast. It stops when the page is left or after the
     time limit, and offers "Yeniden kontrol et".
- **Advanced settings.** How to change the environment name and release reporting move
  into a closed "Gelişmiş" section. The environment attribute itself cannot be optional:
  OTLP ingestion rejects a resource without it. So every snippet sends `production` by
  default. The direct mode sets it in `OTEL_RESOURCE_ATTRIBUTES`, and both Collector
  configs insert it only when the service does not send its own.
- **Plan and keys** stay on the page, after the steps.

**Out:**

- Backend, API or model changes. The live check uses the existing
  `GET /api/workspaces/v1/current/` (`services[].first_seen_at`).
- Language-specific SDK install guides, Kubernetes or Helm manifests, an installer
  script, and auto-instrumentation agents.
- The landing "Erişim isteyin" CTA and contact form, and the login screen.

**Existing behaviour preserved:**

- The key secret is shown once and never stored in the browser beyond the page.
- The demo project keeps its read-only Kurulum (no key creation).
- The release reporting curl snippet keeps `$SENTINEL_INGEST_KEY` and never embeds the key.

## Acceptance criteria

- [x] Each connection choice renders its snippet with the page origin, `/api/otlp` and
      `http/protobuf` where it applies → `auto:test`
- [x] Without a new secret every snippet uses a placeholder or `${SENTINEL_INGEST_KEY}`.
      With one, only the environment line carries it, never a YAML config body → `auto:test`
- [x] The live check polls at most every 5 s, stops after 10 min, on leaving the page and
      once a service arrives, and announces each new service once → `auto:test`
- [x] "OpenTelemetry" appears only in the FAQ, the Kurulum technical tabs and docs → `auto:test`
- [x] Suites, type check and build pass → `auto:check`
- [x] Direct mode: a local service started with only the shown environment variables
      appears in step 3 within a minute → `manual:api` + `manual:ui`
- [x] Docker Compose mode: the shown block starts a Collector that forwards a demo
      service's data → `manual:api`
- [x] Kurulum reads clearly in light, dark and at 375 px; the steps work by keyboard and
      the live status is announced → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `frontend/src/views/SetupView.vue` | Three steps, connection choice, live check, "Gelişmiş" section |
| `frontend/src/workspace/plan.ts` | `directSnippet`, `composeSnippet`, the existing collector snippet, key placeholder rule |
| `frontend/src/workspace/connection-check.ts` (new) | Poll timer, stop rules, new-service diff |
| `LandingPage.vue`, `SignupPage.vue`, `FirstSteps.vue` | Plain wording instead of "OpenTelemetry Collector" |
| `docs/` | A short connection guide with the same three choices |
| `backend/demo/models/workspaces.py` | Docstring only: `WorkspaceService` no longer counts against a limit |

## Resolved questions (approved 2026-12-05)

1. "Doğrudan" is the default choice.
2. The Docker Compose choice ships in this spec.
3. The live check polls every 5 s for up to 10 minutes.
