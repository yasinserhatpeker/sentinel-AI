---
slug: setup-simplification
title: A guided Kurulum page that connects services in a few steps, in plain language
author: Yasin Serhat Peker
area: frontend
status: active
created: 2026-12-05 20:54
updated: 2026-12-05 21:03
---

# Tasks — A guided Kurulum page that connects services in a few steps, in plain language

## Phase 0 — Probe and gates

- [x] Read the Kurulum view, snippet helpers, OTLP routes and content rules.
- [x] Confirm the telemetry and privacy gate in `design.md` (direct SDK export, approved 2026-12-05).
- [x] Resolve open questions 1–3 (approved 2026-12-05).
- [x] Record verification baselines (backend 247 tests, frontend 123 tests and build).

## Phase 1 — Implement

- [x] Snippet helpers and their tests (`directSnippet`, `composeServiceSnippet`, `composeConfigSnippet`, `keyLine`, environment default in `collectorSnippet`).
- [x] Live check (`workspace/connection-check.ts`) and its tests.
- [x] Kurulum: three steps, connection choice, live check, "Gelişmiş" section; key creation moved into step 1.
- [x] Plain wording on landing, signup, first steps and the Kurulum intro, plus a copy test.
- [x] Connection guide `docs/guides/connect-services.md` and the stale `WorkspaceService` docstring.
- [x] Run the manual checks (direct mode, Compose, mobile, keyboard, light theme).

## Phase 2 — Verification record

| Criterion | Tag | Evidence |
|---|---|---|
| Snippets per choice | `auto:test` | `plan.test.ts` "connects services directly…" and "keeps the key out of every Collector config…" pass, 2026-12-05 |
| Key only on the environment line | `auto:test` | The same tests: with a secret, exactly one line carries it (`export SENTINEL_INGEST_KEY=…`); no Collector config contains `snt_` or the placeholder, 2026-12-05 |
| Live check bounds | `auto:test` | `connection-check.test.ts` 3 tests: 5 s interval, baseline of existing services, one announcement, stop on arrival, expiry after 10 min, no requests while hidden or after stop, 2026-12-05 |
| OpenTelemetry wording | `auto:test` | `sentinel-copy.test.ts` "names OpenTelemetry only in the connection FAQ and the Kurulum connection choices" passes, 2026-12-05 |
| Suites and build | `auto:check` | Frontend 129 passed; `vue-tsc` clean; `vite build` OK; backend 247 tests OK (docstring only), 2026-12-05. No model change, no migration |
| Direct mode | `manual:api` + `manual:ui` | The free test project's Kurulum page was waiting. A temporary key was issued server-side and never printed. A span sender in the `orders-api` image ran with the snippet's variables, pointed at the API inside the Docker network. "kontrol-api bağlandı" showed within seconds and the plan card read 1 servis. The key was revoked, 2026-12-05 |
| Compose mode | `manual:api` | The `sentinel-collector.yaml` produced by `composeConfigSnippet` (generated from the app code) ran in a temporary contrib 0.141.0 container with an `.env` key file (deleted after start). A service sending no environment name reached Sentinel as `compose-kontrol`, and the processor inserted `production`. Container stopped, key revoked, 2026-12-05 |
| Look and access | `manual:ui` | Dark and light themes; at 375 px the steps fit after a `min-width: 0` fix, and code starts below the copy button; arrow keys move Doğrudan → Docker Compose → Mevcut Collector; "Gelişmiş" stays inside the card; the check status is a polite live region, 2026-12-05 |

- [x] Record every automatic command result.
- [x] Confirm the commit trailer uses `Spec: setup-simplification`.
