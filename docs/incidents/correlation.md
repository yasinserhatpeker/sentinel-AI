# Incident correlation and root cause analysis

The local detector scores completed five-minute feature windows. The same Celery task then correlates anomaly decisions under `incident-correlation.v2`, once per workspace:

- **Counting decision.** Each service window has one decision that counts for incidents. When the active Isolation Forest model scored the window, its decision counts and the baseline decisions of that window do not. Without a model decision the static threshold, then Median/MAD, counts, as before. Every decision stays stored and visible.
- **Confirmation.** A new incident opens only when the same service has counting anomalies in two adjacent windows. Both decisions are linked. Late or repeated delivery gives the same result because both neighbouring windows are checked and a decision is linked at most once. A decision already linked to an incident cannot confirm a new one.
- **Joining.** Decisions from the same service or one adjacent service in the order workflow join an open or investigating incident when their windows are at most 15 minutes apart. They need no confirmation. The membership records the rule and detector version.
- **Automatic resolution.** After correlation the task resolves every `open` incident whose member services all have three consecutive normal windows after the incident's last anomaly, searched within 24 hours of it. A gap or an anomaly restarts the run. `resolved_at` is the end of the third window and the timeline records `auto_resolved` with actor `system`, the services, windows and decision IDs. `investigating` incidents are left to the operator. A resolved incident is not reopened; a later anomaly opens a new one.

A single-window anomaly therefore opens no incident. It remains visible on the service page. Demo faults should last at least 10 minutes. `python manage.py incident_noise_report --hours 24 --environment local` replays the v1 and v2 rules over stored decisions and prints, without writing anything, how many incidents each opens and resolves.

The operator dashboard exposes incidents per environment, service and bounded time range. Detail contains the linked anomaly IDs, observed timeline, scoped metric values, technical log/request span events and deployment references. Opening an incident and changing status are separate actions. The status path is `open → investigating → resolved`, or `open → resolved`; each transition records an actor ID and timestamp.

The demo services send request outcome log events and request duration spans directly to `POST /api/technical-evidence/v1/` using the same machine signature as metrics. The ingest contract is `technical-evidence.v1`; it accepts at most 50 events, strict technical fields and a seven-day timestamp bound. Raw log messages, request bodies, URLs and arbitrary attributes are rejected. These technical records are deleted with raw metric events according to `RAW_TELEMETRY_RETENTION_DAYS` (default 3). The OpenTelemetry Collector remains a debug exporter for its separate OTLP stream; the incident evidence store does not claim to be a complete distributed tracing backend.

An operator can request advisory root cause analysis. A Celery task builds a bounded `root-cause-context.v2` snapshot and calls the configured external provider. The default OpenAI Responses API requires `INCIDENT_LLM_API_KEY` and `INCIDENT_LLM_MODEL` and sends `store: false`. For a free-tier option, set `INCIDENT_LLM_PROVIDER=gemini`, `GEMINI_API_KEY` and optionally `INCIDENT_LLM_MODEL` (default `gemini-3.1-flash-lite`) in `.env`, then recreate the worker. Both providers receive temporary service, deployment and evidence aliases. Exact timestamps, deployment IDs, trace IDs, correlation IDs and incident IDs stay local. The provider receives allowlisted numeric metrics, technical event codes and alias links between records with the same trace in the same service and compatible deployment. A shared deployment alias indicates association only. Google's free tier has usage limits and states that submitted content may be used to improve its products; use only data appropriate for that policy. No provider key belongs in source control.

Since `root-cause-context.v2` the snapshot also lists releases recorded through `deployment.v1` (see below): releases of the incident's services and of their direct dependencies from 60 minutes before the start to the end of the last anomalous window, at most 10, newest first. Each row carries the minutes before the start and whether the service is a member or a dependency. The provider receives the service and version aliases, the relation and the minutes only. Commit hashes and descriptions stay local. The prompt (`root-cause-prompt.v3`) calls a nearby release a lead worth checking, not proof of causation.

The result must contain a probable root cause, confidence, existing evidence IDs, alternative hypotheses and next steps. The prompt asks the model to cite records supporting its probable cause. Unknown evidence IDs or malformed output cause a failed analysis record. Provider failure leaves incident status unchanged. Temporary evidence and service aliases are restored locally before saving the user-facing result. Analysis is advisory, with no automatic remediation. The context includes at most 20 technical records and 12 distinct metric trace/deployment references; sampling can omit records in high-volume incidents, and a valid citation does not prove the model's causal interpretation.

The local order workflow now forwards a random 32-character trace ID to its downstream HTTP requests. Each service records bounded request outcome and duration evidence under that ID. `GET /api/traces/v1/<trace_id>/` requires authenticated dashboard access and explicit `environment=local`, `service`, `start` and `end` (at most one day); it returns up to 200 retained events in timestamp order with a truncation flag. The incident detail screen can open this cross-service lookup from a technical evidence row. A live local order produced one ID across payments, inventory, notifications and reporting, and the endpoint returned all four services. Old records created before propagation remain separate, and this retained local evidence search is not a general-purpose distributed tracing backend with parent/child span graphs. Transport, rate-limit and 5xx provider errors retry at most twice with short backoff; invalid credentials and malformed output fail immediately. A prior failed attempt remains in audit history, while its later retry completed successfully.

On 26 November 2026, a real Gemini `gemini-3.1-flash-lite` call with synthetic metrics succeeded. An operator-authorized end-to-end run then queued one existing incident, completed it through Celery and saved the result. The context contained three decisions and no available log or trace evidence; the saved result cited three existing evidence IDs. This verifies provider connectivity and persistence, not the factual correctness of the probable root-cause hypothesis. The provider key is stored only in the local `.env` file.

`GET /api/incidents/v1/` requires `environment=local`, `service`, `start` and `end` (maximum 30 days). `GET /api/incidents/v1/<id>/` requires matching environment and member service. `POST /status/` and `POST /analyze/` also require both scope fields. These endpoints require a superuser JWT. The technical ingest endpoint accepts the signed machine principal or authenticated browser JWT.

New incident models require a database migration. The local `migrate-and-run` entrypoint generates it in the runtime migration volume, following the repository rule that generated migrations are not committed. After rebuilding the API and worker, the periodic Celery correlation task links new decisions to incidents.

Historical raw log/span records cannot be reconstructed; they begin accumulating after the demo services are rebuilt.

## Deployment events (`deployment.v1`)

`POST /api/deployments/v1/` records when a service version went live. It accepts the same credentials as technical evidence: a workspace `snt_` key, the local machine signature or a developer JWT. The workspace always comes from the credential.

```json
{"schema_version": "deployment.v1", "events": [{
  "event_id": "UUID", "deployed_at": "ISO-8601", "environment": "production",
  "service": "orders-api", "deployment_id": "v1.4.2",
  "commit": "optional 7-40 hex", "description": "optional, at most 160 characters"
}]}
```

A batch holds 1 to 10 events. Unknown fields, a `deployed_at` more than 5 minutes ahead or older than `RAW_TELEMETRY_RETENTION_DAYS`, and malformed values fail with 400. A repeated `event_id` is counted as a duplicate (202). New services count against the plan's service limit. Releases are deleted with raw telemetry after the retention period and are kept by a project reset. They never open, extend or close incidents.

The demo services post one release with version `demo` (or `SENTINEL_SERVICE_VERSION`) each time their server process starts, so restarting a container shows up as a release on the incident timeline. OTLP `service.version` is still only a label and does not create releases.
