# Incident correlation and root cause analysis

The local detector scores completed five-minute feature windows. The same Celery task then correlates anomaly decisions. For each feature, correlation selects the Isolation Forest decision when anomalous, otherwise the static threshold or Median/MAD decision. Decisions from the same service or one adjacent service in the order workflow join an open incident when their observation windows are at most 15 minutes apart. The membership records the rule and detector version. A resolved incident is not implicitly reopened.

The operator dashboard exposes incidents per environment, service and bounded time range. Detail contains the linked anomaly IDs, observed timeline, scoped metric values, technical log/request span events and deployment references. Opening an incident and changing status are separate actions. The status path is `open → investigating → resolved`, or `open → resolved`; each transition records an actor ID and timestamp.

The demo services send request outcome log events and request duration spans directly to `POST /api/technical-evidence/v1/` using the same machine signature as metrics. The ingest contract is `technical-evidence.v1`; it accepts at most 50 events, strict technical fields and a seven-day timestamp bound. Raw log messages, request bodies, URLs and arbitrary attributes are rejected. These technical records are deleted with raw metric events according to `RAW_TELEMETRY_RETENTION_DAYS` (default 3). The OpenTelemetry Collector remains a debug exporter for its separate OTLP stream; the incident evidence store does not claim to be a complete distributed tracing backend.

An operator can request advisory root cause analysis. A Celery task builds a bounded `root-cause-context.v1` snapshot and calls the configured external provider. The default OpenAI Responses API requires `INCIDENT_LLM_API_KEY` and `INCIDENT_LLM_MODEL` and sends `store: false`. For a free-tier option, set `INCIDENT_LLM_PROVIDER=gemini`, `GEMINI_API_KEY` and optionally `INCIDENT_LLM_MODEL` (default `gemini-3.1-flash-lite`) in `.env`, then recreate the worker. The Gemini request replaces service and evidence identifiers with temporary aliases and excludes exact timestamps, deployment IDs, trace IDs and correlation IDs. It sends only allowlisted numeric metrics and technical event codes. Google's free tier has usage limits and states that submitted content may be used to improve its products; use only data appropriate for that policy. No provider key belongs in source control.

The result must contain a probable root cause, confidence, existing evidence IDs, alternative hypotheses and next steps. Unknown evidence IDs or malformed output cause a failed analysis record. Provider failure leaves incident status unchanged. Gemini's temporary service aliases are restored locally before saving the user-facing result. Analysis is advisory, with no automatic remediation.

On 26 November 2026, a real Gemini `gemini-3.1-flash-lite` call with synthetic metrics succeeded. An operator-authorized end-to-end run then queued one existing incident, completed it through Celery and saved the result. The context contained three decisions and no available log or trace evidence; the saved result cited three existing evidence IDs. This verifies provider connectivity and persistence, not the factual correctness of the probable root-cause hypothesis. The provider key is stored only in the local `.env` file.

`GET /api/incidents/v1/` requires `environment=local`, `service`, `start` and `end` (maximum 30 days). `GET /api/incidents/v1/<id>/` requires matching environment and member service. `POST /status/` and `POST /analyze/` also require both scope fields. These endpoints require a superuser JWT. The technical ingest endpoint accepts the signed machine principal or authenticated browser JWT.

New incident models require a database migration. The local `migrate-and-run` entrypoint generates it in the runtime migration volume, following the repository rule that generated migrations are not committed. After rebuilding the API and worker, existing decisions can be linked with:

```sh
python manage.py backfill_incidents --environment local --start 2026-11-01T00:00:00Z --end 2026-11-26T00:00:00Z
```

This command accepts a maximum 30-day UTC interval and can be rerun safely. Historical raw log/span records cannot be reconstructed; they begin accumulating after the demo services are rebuilt.
