---
slug: otlp-ingestion
title: Receive telemetry over OTLP without code changes in the monitored service
author: Yasin Serhat Peker
area: telemetry
status: active
created: 2026-12-04 22:13
updated: 2026-12-04 22:39
---

# Design — OTLP ingestion

## Approach

**Flow.**

```text
service in any language
  ├─ spans: auto-instrumentation | eBPF | proxy/ingress ──OTLP──┐
  └─ container CPU/memory: Docker ── docker_stats receiver ─────┤
                                                                 ▼
  Collector (service mapping, environment check, attribute allowlist, batch)
  → OTLP/HTTP + bearer key → /api/otlp/v1/{traces,metrics}
  → existing TelemetryEvent / TechnicalEvidence → aggregation → detection → incidents
```

**Conversion (`otlp_ingestion.py`, pure functions, unit-tested).**

- Resource attributes give the context:
  - `service.name` → `service` (must match the existing service regex);
  - `deployment.environment.name` or `deployment.environment` → `environment`
    (only `local` accepted);
  - `service.instance.id` or host name → `instance`;
  - `service.version` → `deployment_id`.
- **SERVER span** → three metric events, using the names the detector already reads:
  - `http.server.request_count` = 1;
  - `http.server.error_rate` = 1 if `http.response.status_code` ≥ 500 or span status is
    ERROR, else 0;
  - `http.server.duration` = span duration in ms.

  It also produces one `technical-evidence` span record (kind `span`, event code
  `http.server`, trace id, duration, severity).
- **CLIENT span with `db.system`** → `db.query.duration` (ms) and
  `db.connection.usage` = 1.
- **Metrics (allowlist only), from the Collector's `docker_stats` receiver:**
  - `container.cpu.utilization` → `runtime.cpu.usage` (percent);
  - `container.memory.usage.total` (bytes) → `runtime.memory.usage` (MB).

  The service comes from the Compose label `com.docker.compose.service`, which the
  Collector copies into `service.name`. The instance comes from `container.name`.
  Gauge and sum data points are read. Histograms and every other metric are ignored and
  counted as rejected. In-process runtime metrics are ignored on purpose: one source per
  value, the same for every language.
- **Missing inputs.** Services without database spans have no `db.query.duration`.
  The implementation first tests how features and the detector behave with that input
  absent. If it raises or reads absence as zero, the feature is marked "not measured"
  and excluded for that service, in this spec.
- **Dimensions:** only `http.route` (templated route, never the raw path) and
  `http.request.method`, within the existing 10-key and value regex limits.
- **Event ids:** UUIDv5 over `trace_id + span_id + metric name` (spans) or
  `service + instance + metric + time` (metrics). Retries are idempotent through the
  existing duplicate handling.
- **Timestamps:** span end time; the existing 7-day / +5-minute window applies.

**Limits (fail closed).**

- Body ≤ 1 MiB; at most 2,000 spans or 2,000 data points per request.
- Content type must be `application/x-protobuf`; gzip `Content-Encoding` is accepted,
  with the decompressed size also capped.
- A decode error rejects the whole request with 400.
- Per-item problems (bad service name, other environment) drop that item. They are
  reported in the OTLP `partialSuccess` (`rejected_spans` / `rejected_data_points`)
  with a bounded error message.

**Persistence.** Converted events go through the same `persist_metric_events` and
`persist_technical_evidence` functions and the same inline aggregation debounce as the
current views. Converted events are written in chunks of 100 to respect the existing
batch semantics.

**Collector.**

- `docker_stats` receiver (local only): reads `/var/run/docker.sock` mounted
  read-only, 15-second interval, only containers with a Compose service label in the
  monitored list. Verified on Docker Desktop for Mac (2026-12-04): works with
  `api_version: "1.44"` and the Collector running as root.
- `resource` processor: set `deployment.environment.name=local` if missing.
- `attributes` / `transform` processor: delete `url.full`, `url.query`,
  `http.request.header.*`, `user.*`, `enduser.*`, `db.statement` and
  `db.query.text`.
- `batch` processor (≤ 1,000 items).
- `otlphttp/sentinel` exporter: endpoint `http://api:8000/api/otlp`, header
  `Authorization: Bearer ${env:SENTINEL_OTLP_INGEST_KEY}`, retry on.
- The `debug` exporter stays for local inspection, with verbosity lowered to `basic`.

**Demo service.**

- `notifications-api` image gains `opentelemetry-distro` and runs
  `opentelemetry-instrument` with `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT`
  (the Collector) and `OTEL_PYTHON_LOG_CORRELATION`.
- `SENTINEL_DIRECT_TELEMETRY=false` makes our middleware skip publishing. Fault hooks
  still run.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention: the same `TelemetryEvent` and `TechnicalEvidence` rows
  as today, under `RAW_TELEMETRY_RETENTION_DAYS`. The raw OTLP body is decoded in
  memory and never stored.
- Migration required: no.

### Authentication and query visibility

- Status: `confirmed` (open question 4 approved)
- Access mode: a machine principal from a constant-time bearer-key comparison. The
  endpoint is write-only and has no query path. Without a configured key the endpoint
  is disabled (503), so it cannot run open by accident.
- Denial behaviour: 401 with `WWW-Authenticate: Bearer`; browser sessions are not
  accepted.

### Mutation, audit and logging

- Status: `confirmed`
- State change: insert-only telemetry rows, as today.
- Logs: one line per request with counts (accepted, rejected, duplicates), service names
  and a correlation id. Never the key, attributes or payload.

### Telemetry contract and privacy

- Status: `confirmed` (open questions 1 and 3 approved)
- Language independence: the stored contract does not depend on the sender's language;
  the language only decides whether database spans are present.
- Schema: input is OTLP v1 (protobuf); output is the existing `telemetry.v1` and
  `technical-evidence.v1`. No new stored schema.
- Cardinality: two dimensions only, with the templated route. A service with more than
  200 distinct routes per minute is capped and the rest counted as rejected.
- Redaction: allowlist in the API (authoritative), plus deletion in the Collector
  (defence in depth). No external egress.

### Operational safety

- Status: `confirmed`
- Retries: idempotent through deterministic event ids. The Collector retries with
  backoff. A 429 or 503 from the API is retryable under OTLP rules.
- Fault injection: unchanged; still local only.
- Docker socket: mounted read-only into the Collector, local Compose only. It is a
  privileged read path; it is not part of any non-local deployment.
- Rollback: remove the exporter from the Collector config and set the demo service back
  to direct telemetry; the endpoint without a key returns 503.

## Probe findings

- `backend/demo/views.py:132` — `TelemetryIngestView` uses `TelemetryBatchSerializer`
  (≤ 100 events, `environment` only `local`) and `persist_metric_events`, then
  debounced `aggregate_minute`.
- `backend/demo/machine_authentication.py:22` — the HMAC signature is derived from
  `SECRET_KEY`; demo-only.
- `demo-services/common/telemetry.py:69` — the metric names the pipeline reads:
  `http.server.request_count`, `http.server.error_rate`, `http.server.duration`,
  `runtime.cpu.usage`, `runtime.memory.usage`, `db.connection.usage`,
  `db.query.duration`.
- `backend/demo/detection/isolation_forest.py:46` — features include memory, database
  p95 and queue depth.
- `backend/requirements.txt` — `opentelemetry-exporter-otlp-proto-http` is installed, which
  brings `opentelemetry-proto` and `protobuf`.
- `telemetry/collector-config.yaml` — only the `debug` exporter.

## Implementation findings

- **Docker Desktop scrape timeouts.** `docker_stats` reports `context canceled` for
  some containers each round with about 25 containers running. `collection_interval:
  30s` and `timeout: 25s` keep the monitored container scraped every round; errors on
  other containers remain as log noise. They are not forwarded.
- **Source switch shifts feature values (2026-12-04).** For `notifications-api`, the
  direct sender reported per-request process CPU (about 42 %), process RSS (about
  83 MB) and per-request summed query time (8–14 ms p95). The OTLP path reports
  container CPU (about 4 %), container memory (about 67 MB) and per-query duration
  (about 1.5 ms). The active Isolation Forest model for this service
  (`if-205a64d4919c4f01940caeccb1e0117f`) uses `cpu_average`, `memory_average_mb` and
  `db_query_p95_ms`, so it was trained on the old meanings. A service that changes
  source needs a new baseline: retrain its model once enough OTLP history exists. The
  author decides how to handle the gap.

## Rejected alternatives

| Option | Why not |
|---|---|
| Reading the service's repository, as a fallback for unsupported languages | Code does not produce runtime measurements; measuring would still mean changing it. The network and container layers cover every language. |
| In-process runtime metrics (`process.*`) for CPU and memory | Depend on language support; container stats work for every language. |
| Collector `spanmetrics` connector producing metrics only | Loses trace ids, so incidents cannot link evidence. |
| Collector writing directly to PostgreSQL | Bypasses validation, auth and the allowlist. |
| OTLP/JSON | Not the Collector default; protobuf already available. |
| Storing raw OTLP for later | Unbounded and may hold personal data. |

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Monitor through OTLP and a Collector, not repository access | Author question; industry practice. |
| 2026-12-04 | Spec approved with all five proposals | Author approval. |
| 2026-12-04 | The Collector drops spans whose `service.name` starts with `sentinel-` | The API and workers already export their own spans to the same Collector; forwarding them would ingest SentinelAI as a monitored service and loop on its own ingest requests. |
| 2026-12-04 | Only `docker_stats` metrics are forwarded; OTLP metrics from services stay local (debug), and `notifications-api` sets `OTEL_METRICS_EXPORTER=none` | One source per value; avoids every batch being reported as rejected. |
| 2026-12-04 | Demo dependency calls also send W3C `traceparent` built from `X-Trace-ID` | Keeps one trace across the direct-sender services and the auto-instrumented `notifications-api`, so incident evidence links survive. |
| 2026-12-04 | Health and fault-control paths excluded with `OTEL_PYTHON_DJANGO_EXCLUDED_URLS` | The direct sender also skips them; they are not user traffic. |
| 2026-12-04 | Option 1 for the source switch: retire the old `notifications-api` model (`if-205a64d4919c4f01940caeccb1e0117f`, 19:38 UTC), let the static-threshold and median/MAD detectors run meanwhile, generate about 4.5 h of demo traffic, then retrain on OTLP-only windows and run the fault experiment | Author choice. Reversible: the old model can be set active again. |
| 2026-12-04 | The route cap (200) applies per request and service, not per minute | Needs no shared state; the Collector batch bounds a request. |
| 2026-12-04 | `docker_stats` needs `api_version: "1.44"` and the Collector runs as root to read the socket | Probe on Docker Desktop: the default API version 1.25 is refused; the socket is root-only in the VM. Local Compose only. |
| 2026-12-04 | Data must arrive whatever the service's language; CPU and memory from container stats; network-layer option documented | Author requirement. |

## Rules consulted

- `AGENTS.md` / `CLAUDE.md`, `specs/README.md`
- `backend/.ai/` (conventions, DRF views, authorization, testing)
- `specs/archive/2026-10-18-telemetry-ingestion/`
