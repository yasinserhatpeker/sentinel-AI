---
slug: deployment-events
title: Deployment events recorded at release time and linked into incident context and timeline
author: Yasin Serhat Peker
area: backend
status: active
created: 2026-12-05 20:01
updated: 2026-12-05 20:22
---

# Design — Deployment events recorded at release time and linked into incident context and timeline

## Approach

1. **Model.** `DeploymentEvent(WorkspaceOwned)` with `event_id` (UUID), `deployed_at`,
   `ingested_at`, `environment`, `service`, `deployment_id` (96), `commit` (40, blank),
   `description` (160, blank). Unique (workspace, event_id); index on
   (workspace, environment, service, deployed_at).
2. **Ingest.** `DeploymentIngestView` mirrors `TechnicalEvidenceIngestView`:
   `ingest_workspace(request)`, `use_workspace`, batch serializer, `register_services`, bulk
   insert with `ignore_conflicts`, response `{"schema_version": "deployment.v1", "accepted",
   "duplicates"}` with 202. Service-limit errors reuse `_limit_response`. Description is
   stripped of control characters and is never logged.
3. **Context.** `build_incident_context` queries `DeploymentEvent.objects` (workspace
   scoped by the analysis task) for `services ∪ dependencies(services)` in the incident
   environment between `started_at - 60 min` and the end of the last anomalous window (`last_seen_at + 5 min`), ordered by `-deployed_at`,
   limit 10. Evidence IDs join `evidence_ids`. `CONTEXT_VERSION = "root-cause-context.v2"`;
   v1 contexts stored on earlier analyses stay readable.
4. **Prompt.** `_free_provider_context` aliases deployment labels with the existing
   `deployment_N` scheme and services with `service_N`; it adds only service alias, version
   alias, `minutes_before_start` and `relation`. `PROMPT_VERSION` becomes
   `root-cause-prompt.v3` with one sentence on causation.
5. **Detail payload.** The incident detail response already carries the freshly built
   context, so `context.deployments` (with commit and description) reaches the timeline
   without a new field or request.
6. **Demo services.** `publish_deployment(service)` in `demo-services/common/telemetry.py`
   is called from `TelemetryMiddleware.__init__`, which Django runs once per server process.
   Celery workers never build the middleware, so each service reports one release per start.
   The `event_id` is fixed per start, and the daemon thread retries up to five times, three
   seconds apart, while the API is still starting.
7. **Interface.** `IncidentWorkspace.vue` merges `deployments` into the timeline sorted by
   time with a muted style and the label "Yeni sürüm yayınlandı". Kurulum shows a curl
   example that reads the key from `$SENTINEL_INGEST_KEY`, the variable step 1 already
   names, so the page never holds a key.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Deployment events are workspace-owned and follow the raw telemetry retention; the existing
  retention task deletes them by `deployed_at`. Project reset does not delete them, like
  other history.
- Migration required: yes, generated outside the source tree: new table `DeploymentEvent`
  with its unique constraint and index. No data change.

### Authentication and query visibility

- Status: `confirmed`
- Write: workspace key, local machine signature or developer JWT, as for technical
  evidence. Read: only through incident detail and analysis, scoped by the selected
  workspace. Commit hash is visible to dashboard users; description is shown as plain text.

### Mutation, audit and logging

- Status: `confirmed`
- Only ingest writes. Logs carry workspace slug, accepted and duplicate counts. Description
  and commit are not logged.

### Telemetry contract and privacy

- Status: `confirmed`
- New contract `deployment.v1`, documented in `docs/`. Free text is limited to 160
  characters and never sent to the LLM. Version labels are aliased in the prompt.

### Operational safety

- Status: `confirmed`
- Ingest is idempotent by `event_id`. Demo start-up publishing never blocks or crashes a
  service. Rollback: code revert; the table can stay empty. No fault-injection change.

## Probe findings

- `backend/demo/models/telemetry.py:117` — `TechnicalEvidence` already carries
  `deployment_id` (max 96) as a label only.
- `backend/demo/incident_analysis.py:66–155` — `deployment_references` is built from
  telemetry events with a non-empty label; the comment states a shared label is not
  causation. `availability.deployments` is shown as "Sürüm değişiklikleri".
- `backend/demo/otlp_ingestion.py:142` — OTLP `service.version` becomes `deployment_id`.
- `demo-services/common/telemetry.py` — demo services send `deployment_id="compose-local"`
  through the machine-signature path in daemon threads.
- `backend/demo/views/ingestion.py:168` — `TechnicalEvidenceIngestView` is the pattern to
  copy for authentication, workspace and service-limit handling.
- `IncidentWorkspace.vue:79` — timeline labels are a static map by `event_type`.

## Decision log

- 2026-12-05 — Open questions resolved as recommended: 60-minute lookback, no OTLP-derived
  releases, dependency releases shown and marked "bağımlı servis".
- 2026-12-05 — The detail payload reuses `context.deployments` instead of a new field.
- 2026-12-05 — The demo start-up hook lives in the shared middleware constructor, not in
  each `AppConfig`, so all five services get it from one place and workers stay silent.
- 2026-12-05 — The Kurulum example uses `$SENTINEL_INGEST_KEY` instead of a `<ANAHTAR>`
  placeholder. A long command scrolls inside its block instead of widening the page.
- 2026-12-05 — The batch serializer reports unknown top-level fields as a mapping, because
  DRF cannot render a bare message from a top-level `to_internal_value`.
- 2026-12-05 — The upper bound is the end of the last anomalous window, not its start. The
  live check showed a restart at 17:11 inside the 17:10 window that `last_seen_at` alone
  left out.
