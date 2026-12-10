---
slug: fault-separation-analysis-accuracy
title: One incident per fault, working queue and CPU signals, and measured root-cause accuracy
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-10 08:56
updated: 2026-12-10 09:18
---

# Design — One incident per fault, working queue and CPU signals, and measured root-cause accuracy

## Approach

Measurement first, then the fixes it needs. The order is chosen so that every later step
can be scored.

1. **Evaluation spacing.** `run_full_fault_holdout --gap-minutes N` waits until the
   previous fault's recovery has ended and the incident it opened has resolved, then N more
   minutes, before the next fault. Default stays as today. Proposed value for evaluation: 30.
2. **Correlation v3.** `_related_incident` keeps "same service within 15 minutes". The
   dependency rule changes: an anomaly in a related service joins an open incident only if
   that incident had a counting anomaly in the last 2 feature windows (10 minutes), not
   merely a `last_seen_at` within 15 minutes. Otherwise the confirmation rule opens a new
   incident. `CORRELATION_VERSION = "incident-correlation.v3"`; existing incidents keep v2.
   Two windows is the starting value; the correlation tests (join and split cases) and the
   spaced holdout decide whether it stays, and any change is recorded in the decision log.
3. **Queue peak.** Decided: move the active models to `features.v3`, which already
   stores the minute peak, by training candidates on v3 with the existing training command
   and comparing them with `show_model_scores --candidate`. Activation needs the user's
   separate approval, as in `memory-pressure-detection`.
4. **CPU.** Phase 0 probe: send a request to orders-api during a `cpu_spike` fault and
   read the emitted `runtime.cpu.usage`. Candidates: the fault is not reaching the worker
   that serves the traffic, the measured request path skips the burn, or weighting by
   request count hides it. The fix follows the finding and is recorded here.
5. **LLM determinism and structure.**
   - Gemini: `generationConfig.temperature = 0`, schema gains `root_service`.
   - OpenAI Responses API: `temperature: 0` where the configured model supports it, and
     `text.format` with a strict JSON schema mirroring the Gemini schema.
   - `validate_llm_result` requires `root_service` to be one of the context's service
     aliases, restores it like other aliases, and stores it.
   - An `analysis_output_invalid` or `analysis_evidence_invalid` first answer is retried
     once in the same task attempt; a second failure keeps today's failure codes.
   - `PROMPT_VERSION = "root-cause-prompt.v5"`.
6. **Accuracy command.** `show_analysis_accuracy --start --end [--lang tr|en]` reads
   completed experiments, finds the incident holding each experiment's fault window via
   `IncidentMembership`, and reports per fault type and overall: experiments, incidents
   found, incident root = injected service, analyses complete, LLM `root_service` =
   injected service. Older analyses without `root_service` count as "not scorable", never
   as matches parsed from free text.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: no new table. `root_service` is a new
  key inside the existing `IncidentAnalysis.result` JSON. Correlation v3 affects only
  incidents created after deployment. Existing retention rules apply unchanged.
- Migration required: no. `features.v3` fields already exist.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: no new endpoint. The new management command runs inside the API
  container with the existing local environment scope (`environment="local"`) and the
  workspace scoping used by other score commands.
- Denial behaviour: not applicable to a local developer command; no HTTP exposure.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: correlation writes incidents and timeline events as today, with
  `rule` names in timeline details. The holdout writes experiments as today. The accuracy
  command writes nothing.
- Audit and safe logging decision: the retry is logged with the failure code only, never
  the provider output or context.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: `features.v3` already exists; no new metric
  names or dimensions. Analysis result schema adds one bounded string.
- Redaction and external-egress decision: the provider still receives the same redacted,
  bounded context; the retry doubles egress for at most one call per analysis. The
  accuracy command never calls the provider; it reads stored results only (user, 2026-12-10).

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: the analysis retry is bounded
  to one extra call and keeps the existing transient-retry schedule. Fault injection stays
  local and allowlisted; the gap mode only waits longer. Rollback: correlation and prompt
  versions are constants, and an inactive candidate model needs no rollback. The product
  correlation change is approved (user, 2026-12-10); containers are rebuilt only when no
  holdout is running.

## Probe findings

- `backend/demo/incidents.py` — `CORRELATION_WINDOW = 15 min`, `QUIET_WINDOWS_TO_RESOLVE = 3`;
  dependencies form a chain orders → payments → inventory → notifications → reporting, so
  every holdout service is related to its neighbour.
- 2026-12-09 holdout — all eight experiments map to incident `07fe23f6` (10:55–13:30 UTC,
  root `notifications-api`), which was already open before the first fault at 12:15.
- All 132 completed experiments: 85 in an incident, 23 with matching root service; 41
  with a complete analysis, 18 naming the injected service in free text.
- `telemetry_pipeline/features.py:60` — v2 `queue_depth_max` uses `last_value`; line 274
  — v3 uses the minute `maximum`. reporting-worker 12:45 UTC: aggregate maximum 30, v2 0,
  v3 30.
- `demo-services/common/middleware.py:45,59,104` — CPU percent is per request, process
  time over duration, and the burn sits inside the measured span; the measured drop is
  therefore unexplained.
- CPU probe, 2026-12-10 05:40 UTC `cpu_spike` on orders-api (burn 400 ms per request):
  the dashboard CPU is `container.cpu.utilization` from the collector's `docker_stats`
  (30 s samples, share of 4 cores), not the middleware value. At about 2 requests per
  30 s the burn added roughly 1-6 points, and samples fell to 0.02 after the fault.
  Fix: a cpu-spike fault also runs one busy thread per process for the fault's length,
  stopped within a second when the fault ends or changes.
- `backend/demo/incident_analysis.py:452–474` — no temperature in either request; schema
  only for Gemini. Active provider: `gemini:gemini-3.1-flash-lite`. Outcomes so far: 40
  complete, 1 `analysis_evidence_invalid`, 1 `analysis_provider_unavailable`.
- LLM `confidence` is stored but not shown in the dashboard.

## Grounded root-cause context (item 6)

- **Deviations.** For each member decision, compare each `METRIC_FIELDS` value with the
  same service's non-anomalous windows in the 24 hours before the incident start (at
  least 12), using the Median/MAD robust score already in `detection/baseline.py`. Send
  only metrics with |score| ≥ 3.5, as `{metric, value, normal, score}`, highest first,
  at most 4 per decision. With too little history, send `normal: null`, so the model
  knows the reference is missing.
- **Onset.** Per service, the minutes from the incident start to its first anomalous
  window. Relative minutes only; exact times stay out, as now.
- **Edges.** Aliased `calls` pairs from `incidents.DEPENDENCIES`, restricted to member
  services.
- **Check catalogue.** A fixed map from signal to checks, sent in the prompt: database
  query time → slow queries and connection pool; queue depth or age → worker health and
  consumer count; failed tasks → task error logs; memory → memory growth and restarts;
  CPU → busy code paths; error rate → error logs and recent release; latency alone →
  the service's own slow calls, then its downstream dependency. Next steps must target
  the root service's deviating signals first.
- **Consistency checks.** After schema validation: at least one cited decision belongs to
  `root_service`; a next step that names a service alias outside the incident fails.
  Both raise `analysis_output_invalid`, so the existing single retry applies.
- **Freshness.** The analysis stores the incident's membership count; the API reports
  `outdated: true` when the incident has more members now, and the dashboard shows it
  with the existing request action.
- **Versions.** `root-cause-context.v3`, provider context `root-cause-provider-context.v3`,
  prompt `root-cause-prompt.v6`.
- **Bounds.** Deviation lists replace full metric maps, so the body shrinks. The 24 000
  byte cap is unchanged.

## Rejected alternatives

| Option | Why not |
|---|---|
| Score the LLM by searching its free text for a service name | Ambiguous: the text names several services. A structured field is unambiguous |
| Shorten `CORRELATION_WINDOW` globally | Would also split one real cascade into several incidents |
| Recompute `features.v2` history with the peak | Silently changes data the active models were trained and scored on |
| Raise traffic to make CPU visible | Treats a symptom before the cause is known |

## API and data contract

- Endpoint(s): no new endpoint. Incident detail already returns `analysis.result`;
  `root_service` appears there for new analyses.
- Event/schema fields: `IncidentAnalysis.result.root_service: string` (service alias
  restored to the service name); `result.prompt_version = "root-cause-prompt.v5"`.
- Query parameters and response shape: unchanged.
- Compatibility: older results without `root_service` stay valid; the frontend type marks
  it optional.

## Impact analysis

- Changed: incident grouping for new incidents, analysis request and result, holdout
  command, feature schema used by candidate models.
- Possibly affected: the dashboard's incident list (more, shorter incidents), experiment
  flow links ("olaya eklendi" vs "olay açıldı"), `show_model_scores` window counts.
- Risk: correlation v3 may split a genuine multi-service cascade if its root goes quiet
  early. Mitigation: tests for both cases and a spaced holdout before activation.
- Recommendation: implement in the order of the Approach; do not activate v3-trained
  models in the same change.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-10 | Opened as draft after a code and data review | Merged incidents make detection and LLM accuracy unmeasurable |
| 2026-12-10 | User accepted all recommendations and approved the spec: correlation v3 plus 30-minute evaluation gap, `features.v3` candidates, stored-results-only accuracy | Answers to open questions 1–4 |
| 2026-12-10 | Correlation v3 refined: same-service join uses that service's own last membership window; dependency join needs a related member anomalous within `DEPENDENCY_ACTIVE_WINDOW` (5 min) | The first version kept the incident's `last_seen_at` and changed nothing in replay. Replay of 2026-12-09 10:00-14:00: v2 4 incidents, 3/16 roots correct; v3 11 incidents, 8/16 |
| 2026-12-10 | Baseline accuracy, all completed experiments to 2026-12-10: incident found 80/127 (63.0%), incident root correct 21/127 (16.5%); suggestion root not scorable, as no stored result has `root_service`. 2026-12-09 holdout: 8/8 found, 1/8 root correct, all eight in one incident | First run of `show_analysis_accuracy` |
| 2026-12-10 | Holdout gap is 0 or 15-60 minutes, counted from the end of recovery | 15 minutes lets an incident resolve; evaluation runs use 30 |
| 2026-12-10 | Proposed item 6, grounded context, after reading stored answers: one analysis of a merged incident blamed inventory-api database time for five different faults | The context has values but no normal, onset or dependency; awaiting user approval |
| 2026-12-10 | User approved item 6 with both recommendations: no backend ranking in the context; an offline v5/v6 comparison command that calls the provider and writes nothing | Answers to open questions 5 and 6 |
| 2026-12-10 | The offline comparison runs the same prompt v6 on the raw v2 context and the grounded v3 context, instead of prompts v5 and v6 | v5 differs from v6 only by the reasoning text, which refers to fields that exist only in v3; the context is the variable under test |
| 2026-12-10 | OpenAI reasoning models (`o1`, `o3`, `o4`, `gpt-5`) get the schema but no temperature | They reject a sampling temperature |

## Rules consulted

- `AGENTS.md`
- `CLAUDE.md` (security invariants: advisory, redacted LLM output; traceable decisions)
- `specs/README.md`
- `specs/memory-pressure-detection/` (activation approval and candidate scoring pattern)
