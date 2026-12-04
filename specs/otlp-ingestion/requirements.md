---
slug: otlp-ingestion
title: Receive telemetry over OTLP without code changes in the monitored service
author: Yasin Serhat Peker
area: telemetry
status: active
verification: full
created: 2026-12-04 22:13
updated: 2026-12-04 22:28
branches: feature/otlp-ingestion → main
---

# Receive telemetry over OTLP without code changes in the monitored service

## Problem

SentinelAI can only watch services that carry our own sending code:

- `demo-services/common/middleware.py` and `telemetry.py` build `telemetry.v1` batches.
- Those batches are posted to `/api/telemetry/v1/` and `/api/technical-evidence/v1/`
  with a signature derived from the Django secret.

A real team would have to change their codebase, or give us their repository, before
Sentinel could watch it. The OpenTelemetry Collector in `telemetry/collector-config.yaml`
already receives OTLP, but it only prints to its console (`debug` exporter).

Data must be received correctly whatever language the monitored service is written in.
Repository access is not a fallback: reading code does not produce runtime measurements,
and measuring would still mean changing that code.

The standard path is the opposite: the team runs OpenTelemetry auto-instrumentation (or an
eBPF agent) and a Collector, and the Collector sends OTLP to the monitoring product. No
repository access and no code change are needed.

## Scope

**In:**

- **OTLP/HTTP receiver in the API.**
  - `POST /api/otlp/v1/traces` and `POST /api/otlp/v1/metrics`, following the
    OTLP/HTTP specification (binary protobuf; see open question 1).
  - Received spans and metrics are converted into the existing `telemetry.v1` metric
    events and `technical-evidence` records. Aggregation, features, detection,
    incidents and suggestions run unchanged.
  - Only allowlisted fields are kept; the raw OTLP payload is never stored (see design).
- **Language-independent baseline.** Every service gets the detector's core inputs
  without any language support:
  - request count, error rate and p95 duration from spans (auto-instrumentation, eBPF or
    a proxy that emits spans);
  - CPU and memory per container from the Collector's `docker_stats` receiver, mapped
    to the service by its Compose service label.

  Database query duration and trace links are added only when the service's language
  has auto-instrumentation. Their absence must not break detection.
- **Transport.** The API accepts OTLP over HTTP with protobuf bodies. Services may send
  to the Collector over gRPC or HTTP, in protobuf or JSON; the Collector always forwards
  OTLP/HTTP + protobuf. Non-OpenTelemetry senders keep using `/api/telemetry/v1/`.
- **Ingestion key.** A per-environment ingestion key from the environment
  (`SENTINEL_OTLP_INGEST_KEY`), sent by the Collector as a bearer header. It is never
  written to source, specs, fixtures or logs.
- **Collector export.** `telemetry/collector-config.yaml` gains a pipeline that:
  - adds or validates `deployment.environment`;
  - drops attributes outside the allowlist (query strings, headers, user fields);
  - batches and exports to the Sentinel OTLP endpoint with the key from its environment.
- **One demo service without our code** (see open question 2). It runs under
  `opentelemetry-instrument` with our sending middleware switched off, and its data
  reaches the dashboard only through the Collector.
- **Documentation** (`telemetry/README.md`): how to connect a service in any language
  without code changes, in this order of preference:
  1. auto-instrumentation where the language supports it (Java, .NET, Python, Node.js,
     PHP; Go through eBPF on Linux; Ruby with a few configuration lines), or the
     OpenTelemetry Operator annotation on Kubernetes;
  2. eBPF instrumentation on Linux hosts, for any language (documented; local trial
     optional);
  3. network layer: a reverse proxy, ingress or service mesh that emits OTLP spans
     (nginx, Envoy, Traefik), for any language (documented).

  Container CPU and memory come from the Collector in every case. A table lists what
  each option provides.

**Out:**

- Repository or source-code access of any kind.
- OTLP logs, gRPC transport and Kubernetes manifests.
- Implementing proxy, ingress or service-mesh configuration (documented only).
- Kubernetes metrics receivers (`kubeletstats`); Docker only in this spec.
- Multi-tenant key management, key rotation UI or a key model (see open question 4).
- Environments other than `local` (the existing contract allows only `local`).
- Changes to detection, correlation or the LLM suggestion contract.

**Existing behaviour preserved:**

- `/api/telemetry/v1/`, `/api/technical-evidence/v1/` and the HMAC signature keep
  working; the other demo services keep their current sender.
- Fault experiments keep working on every demo service.
- Raw telemetry retention stays `RAW_TELEMETRY_RETENTION_DAYS`.

## Acceptance criteria

- [x] Backend tests pass, including new OTLP tests. → `auto:test`
- [x] A SERVER span becomes request count, error and duration events for its service;
      a database CLIENT span becomes a query-duration event; the allowlisted runtime
      container metrics become CPU and memory events. → `auto:test`
- [x] Re-sending the same batch creates no duplicates (event ids derived from trace and
      span ids). → `auto:test`
- [x] `docker_stats` container CPU and memory map to the right service as
      `runtime.cpu.usage` (percent) and `runtime.memory.usage` (MB). → `auto:test`
- [x] A service with spans and container metrics but no database spans gets features
      and detection decisions; the missing database feature does not raise or produce a
      false anomaly. → `auto:test`
- [x] Missing or wrong key → 401; malformed protobuf, wrong content type, oversized body
      or too many spans → 4xx with no partial write; unknown environment or invalid
      service name → rejected and counted in `partialSuccess`. → `auto:test`
- [x] Attributes outside the allowlist never reach the database or logs. → `auto:test`
- [x] Collector configuration validates (`otelcol validate`). → `auto:build`
- [ ] With the demo service on OTLP only, its traffic, a fault experiment and the
      resulting incident appear in the dashboard. → `manual:ui`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/otlp_ingestion.py` | New: protobuf decoding, allowlist, conversion to existing events. |
| `backend/demo/views.py`, `urls.py` | Two OTLP views; bearer-key authentication class. |
| `backend/demo/machine_authentication.py` | `OtlpIngestKeyAuthentication`. |
| `backend/demo/tests/` | OTLP conversion, auth, limits, idempotency and redaction tests. |
| `telemetry/collector-config.yaml` | Processors and `otlphttp` exporter to the API. |
| `docker-compose.yml` | Key variable for API and Collector; read-only Docker socket for the Collector; one demo service on auto-instrumentation. |
| `backend/demo/detection/` | Only if the missing-feature test fails: treat an absent database feature as "not measured". |
| `demo-services/common/middleware.py` | Switch to turn our sender off for that service. |
| `demo-services/common/internal_client.py` | W3C `traceparent` on dependency calls, so traces continue into the auto-instrumented service. |
| `demo-services/notifications-api/Dockerfile` | OpenTelemetry distro and `opentelemetry-bootstrap` (no application code change). |
| `.env.example` | Empty `SENTINEL_OTLP_INGEST_KEY` with how to generate one. |
| `backend/config/settings.py`, `backend/demo/access.py` | Key setting; collector-only permission. |
| `telemetry/README.md` | Connection guide for any language (auto-instrumentation, eBPF, network layer). |

## Open questions

Resolved 2026-12-04 by the author (all five proposals approved as written). The
dashboard PR was already merged, so the branch starts from `main`.

1. **Wire format.** Proposal: accept only binary protobuf
   (`application/x-protobuf`), the Collector default. Decoding uses `opentelemetry-proto`,
   which the backend already installs through `opentelemetry-exporter-otlp-proto-http`;
   no new dependency. OTLP/JSON is left out.
2. **Which demo service moves to OTLP.** Proposal: `notifications-api`. It stays in the
   fault-experiment list (its fault hooks are demo tooling, not monitoring). Our sending
   middleware is switched off for it by an environment flag.
3. **Metrics in the first version.** Proposal: container CPU and memory from the
   Collector's `docker_stats` receiver, so they exist for every language. In-process
   runtime metrics are not used, to avoid two sources for the same value. The Collector
   needs the Docker socket mounted read-only; this is local only.
4. **Ingestion key.** Proposal: one key per environment from `SENTINEL_OTLP_INGEST_KEY`
   (no model, no migration). Per-team keys need a model and are a later spec.
5. **Branch.** Proposal: `feature/otlp-ingestion` from `main` after the dashboard PR is
   merged. Until then it would start from `feature/dashboard-sentinel-design`.
