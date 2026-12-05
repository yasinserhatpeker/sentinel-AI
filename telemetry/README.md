# Connecting a service to SentinelAI

SentinelAI never needs a service's source code or repository. It reads what the service
does while it runs. Any service, in any language, reports through OpenTelemetry to the
Collector in this folder, and the Collector forwards it to SentinelAI.

```text
service (any language)
  ├─ spans: auto-instrumentation │ eBPF │ proxy/ingress ── OTLP ──┐
  └─ container CPU and memory: Docker ── docker_stats ──────────────┤
                                                                     ▼
   Collector (telemetry/collector-config.yaml) ── OTLP/HTTP + protobuf ──▶ SentinelAI /api/otlp
```

Services that already use the SentinelAI JSON sender (`/api/telemetry/v1/`) keep working.

## 1. Turn the receiver on

Put an ingestion key of at least 32 characters in `.env`, for example the output of
`openssl rand -hex 32`:

```text
SENTINEL_OTLP_INGEST_KEY=<your key>
```

The API and the Collector both read it from the environment. Without a key the endpoint
answers `503` and stores nothing. Never put the key in source, specs or fixtures.

## 2. Give the service a name and environment

Every option below uses the standard OpenTelemetry settings:

| Variable | Value |
|---|---|
| `OTEL_SERVICE_NAME` | lowercase service name, e.g. `payments-api` |
| `OTEL_RESOURCE_ATTRIBUTES` | `deployment.environment.name=local,service.version=<release>` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://otel-collector:4318` (HTTP) or `http://otel-collector:4317` (gRPC) |

Exclude health checks and internal control paths from tracing, so they do not count as
user traffic. In Python, for example: `OTEL_PYTHON_DJANGO_EXCLUDED_URLS="health/"`.

## 3. Choose how spans are produced

Pick the first option that fits. All of them send the same OTLP data.

### Option A: auto-instrumentation (no code change)

Only the start command or the environment changes.

| Language | How |
|---|---|
| Python | `pip install opentelemetry-distro opentelemetry-exporter-otlp`, `opentelemetry-bootstrap -a install`, then start with `opentelemetry-instrument <command>` |
| Java | `java -javaagent:opentelemetry-javaagent.jar -jar app.jar` |
| Node.js | install `@opentelemetry/auto-instrumentations-node`, start with `node --require @opentelemetry/auto-instrumentations-node/register app.js` |
| .NET | OpenTelemetry .NET automatic instrumentation (install script, then the `instrument` script) |
| PHP | the `opentelemetry` PHP extension plus the auto-instrumentation packages for the framework |
| Ruby | a few lines: `opentelemetry-sdk` and `opentelemetry-instrumentation-all` gems and one configure block |
| Go | no runtime agent; use option B on Linux |

On Kubernetes the OpenTelemetry Operator does the same with one pod annotation, for
example `instrumentation.opentelemetry.io/inject-java: "true"`.

All demo APIs in `docker-compose.yml` (`orders-api`, `payments-api`, `inventory-api`,
`notifications-api`, `reporting-worker`) are the local example: they run under
`opentelemetry-instrument` (anchor `x-otel-auto-instrumentation`) and send no request
data through SentinelAI code. Their Celery workers still report queue depth directly,
because OTLP has no standard queue-depth signal.

### Option B: eBPF (Linux, any language)

An eBPF agent (OpenTelemetry eBPF Instrumentation, Grafana Beyla) runs next to the
service on a Linux host and reads HTTP and gRPC calls from the kernel. The service, its
image and its code stay untouched. It needs a recent Linux kernel and elevated
privileges on the host. Docker Desktop on macOS runs containers in a Linux VM; a local
trial there is possible but not part of this repository.

### Option C: network layer (any language)

A reverse proxy, ingress or service mesh in front of the service (nginx with its
OpenTelemetry module, Envoy, Traefik, Istio) can emit one server span per request. This
gives request count, errors and latency for any backend.

### What each option provides

| Signal SentinelAI uses | A: auto-instrumentation | B: eBPF | C: network layer |
|---|---|---|---|
| Request count, error rate, p95 latency | yes | yes | yes |
| Trace ids for incident evidence | yes | yes | yes, per proxy hop |
| Database query duration | yes, where the library is instrumented | partly | no |
| CPU and memory | from the Collector (container stats) | same | same |

Detection works without database query duration; that feature is simply not used for
the service.

## 4. CPU and memory

The Collector reads CPU and memory per container from Docker (`docker_stats`). This is
the same for every language. It is forwarded only for the services listed in
`filter/containers` in `collector-config.yaml`; add a service there when it moves to
OTLP. Services still on the direct sender report CPU and memory themselves.

Compose mounts the whole `telemetry/` folder, not the single config file. A file mount
keeps serving the old copy after an editor replaces the file, which once left four
services without CPU and memory. Restart the Collector after any config change:
`docker compose restart otel-collector`.

The Collector needs read-only access to the Docker socket for this. That is a local
Compose setting only.

## What SentinelAI stores

| From | Becomes |
|---|---|
| Server span | `http.server.request_count`, `http.server.error_rate`, `http.server.duration` and one span evidence record |
| Database client span (`db.system`) | `db.query.duration`, `db.connection.usage` |
| `container.cpu.utilization` | `runtime.cpu.usage` (percent) |
| `container.memory.usage.total` | `runtime.memory.usage` (MB) |

Only the service, environment, instance, version, trace id, templated route, method and
status class are kept. URLs, query strings, headers, SQL text and user fields are removed
in the Collector and ignored by SentinelAI. Other spans and metrics are dropped and
reported back to the Collector as rejected.

## Troubleshooting

- `503` from `/api/otlp`: the key is missing or shorter than 32 characters.
- `401`: the Collector and API keys differ.
- Rejected spans with `environment_not_allowed`: set
  `deployment.environment.name=local`.
- Rejected spans with `service_invalid`: use a lowercase name with letters, digits,
  `.`, `_` or `-`.
