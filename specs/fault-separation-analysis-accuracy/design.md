---
slug: fault-separation-analysis-accuracy
title: One incident per fault, working queue and CPU signals, and measured root-cause accuracy
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-10 08:56
updated: 2026-12-10 09:25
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

## External LLM benchmark on RCAEval (item 7, approved 2026-12-10)

- **Data.** The five archives already downloaded for `external-holdout-validation`, kept
  outside the repository. Labels come from the case folder name `<root>_<fault>`.
- **Windows.** Reuse the RCAEval reader with 1-minute windows (medians of 1-second samples,
  at least 40 samples). Pre-injection minutes are the normal baseline of every service in
  that case; post-injection minutes, at most 10, are the incident.
- **Context.** Every service with a meaningful deviation after injection (the same
  `metric_deviations` rules, `DEVIATION_EFFECT`) becomes a member; onset is its first such
  minute. Same aliases, size cap, schema and prompt as the product. RCAEval has no traces
  or queue fields in the simple files, so only CPU, memory, traffic and latency appear.
- **Arms.** (a) Rule baseline without LLM: the service with the largest change ratio at the
  earliest onset; (b) LLM with raw values; (c) LLM with the grounded context. Same cases,
  same order.
- **Score.** Top-1 accuracy of `root_service`, overall and per fault type, with invalid
  answers counted separately. Published figures from the RCAEval paper are quoted only
  after checking them against the paper, with the subset and metric named.
- **Freeze.** The prompt version is recorded with every run. A prompt changed after a run
  is scored again on a new sample seed, never tuned on the scored cases.
- **Safety.** Read-only, no database writes, `--confirm-external-calls` required, at most
  60 cases per run, provider 503s retried as in `compare_analysis_context`.

## Deterministic root-cause engine (item 8, approved 2026-12-10)

- **Measured basis (2026-12-10).** The no-LLM rule (earliest onset, then largest change ratio,
  then robust score) found the root in 9/11 past single-fault incidents, as many as the LLM
  with prompt v7 (which was tuned on them), and in 27/30 RCAEval RE2-SS cases. The two miss
  different incidents.
- **Module.** `sentinel/incidents/root_cause_engine.py` (path in the `repository-layout-cleanup` layout, next to `incidents/analysis.py`), version `sentinel-root-cause-engine.v1`, moved out
  of the benchmark module; the benchmark imports it, so offline and product use one rule.
- **Output.** The same shape as an LLM result (`probable_root_cause`, `root_service`,
  `confidence`, `evidence_ids`, `alternative_hypotheses`, `next_steps`), so the dashboard
  renders it without a new component. The dashboard shows no method label or technical term
  (no "rule based", engine or model name): the finding reads as plain advice to the operator.
  The engine version stays in the API payload for traceability only.
- **Text.** Fixed templates in `tr` and `en`: the reason (metric, value, normal, ratio, onset),
  one check line per deviating signal from the existing check catalogue (moved from the prompt
  text into a shared map that both the prompt and the engine read), and one line naming
  callers that changed after the root. Alternatives are the next candidates.
- **External switch (2026-12-11).** `INCIDENT_LLM_ENABLED` defaults to false. While off, the
  request action answers 403 `analysis_external_disabled`, a queued task fails with that code
  without a call, and the dashboard shows only the built-in finding. Offline comparison
  commands keep their own `--confirm-external-calls` flag.
- **LLM layer.** Optional. It receives the engine finding and may rewrite the text and add
  alternatives; `check_consistency` rejects an answer whose `root_service` differs, and after
  the retry the engine finding is shown with the LLM view as an alternative.
- **Bounds.** No external call, no new storage, computed per request from at most 20 decisions.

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
| 2026-12-10 | Trained five `features.v3` candidates, not activated, with the active models' range and settings (2026-12-05 00:00 to 2026-12-08 00:00 UTC, contamination 0.05, seed 42): orders `if-ab9b2b49…` (454 samples, 9 features, no queue feature selected), payments `if-81c1f004…`, inventory `if-459aa963…`, notifications `if-d58eaeb3…`, reporting `if-5b4a0b02…` (454–459 samples, queue features selected). The active v2 models used 713 samples; v3 rows are sparser in that range | Spec task: queue peak in features. `show_model_scores --candidate` scores a candidate only on experiments that start after it was created, so the spaced holdout is their first score |
| 2026-12-10 | OpenAI reasoning models (`o1`, `o3`, `o4`, `gpt-5`) get the schema but no temperature | They reject a sampling temperature |
| 2026-12-10 | First offline comparison under prompt v6 on 11 single-fault incidents (2026-11-01 to 2026-12-10 06:00 UTC): raw 3/11, grounded 4/11, with 6 and 5 provider errors (HTTP 503) counted as wrong. Inspection of the misses: the grounded context sent harmless deviations (memory falling, CPU from 1 % to 5 %) as evidence, and onset came from the first flagged window, so the model blamed the caller | Explains why v6 did not help |
| 2026-12-10 | Context v4 and prompt v7: a deviation reaches the provider only in the harmful direction and above an effect size per metric (`DEVIATION_EFFECT`, traffic both ways), each with `change` = value / normal; onset is the first window with such a deviation; the reasoning text states the cause-effect rules (caller effects in the same or next window, latency as root signal, fast failures are the service's own). `compare_analysis_context` retries a 503 twice after 15 s instead of scoring it wrong | Raw 8/11, grounded 9/11, no invalid answers, on the same 11 incidents. Tuned on these 11, so the spaced holdout is the unbiased score |
| 2026-12-10 | User approved item 8 with all four recommendations (finding computed on read, LLM sees the engine finding, confidence in words, rule changes scored on new holdouts or seeds). Implementation waits until `repository-layout-cleanup` has moved the files, on a new branch from `core-development` | Avoids conflicts with the file moves; this branch merges with the measurement results only |
| 2026-12-10 | User: the dashboard must not show terms an end user would not understand, such as "rule based"; the engine finding carries no method label in the UI | User direction on item 8 |
| 2026-12-10 | Proposed item 8, a deterministic root-cause engine with the LLM as an optional explanation layer; open questions 10-13. `rule_root` now treats a missing normal or score as 0 instead of failing on product contexts | The rule matched the LLM on past incidents (9/11 each) and scored 27/30 on RCAEval RE2-SS; no cost, no data leaves, same answer every time |
| 2026-12-10 | First RCAEval run, RE2-SS, 30 cases, seed 7, prompt v7: rule 27/30; LLM raw 6/30 and grounded 6/30, but 22 and 23 answers were provider 503s after three tries, so the LLM figure is void (answered cases: raw 6/8, grounded 6/7). RCAEval workload is a rate, not a per-window count; change ratios are unaffected | Re-run with a longer pause on the same seed; the prompt did not change |
| 2026-12-10 | User approved item 7 with all three recommendations: 1-minute windows, no call edges in the main run, at most 60 cases per run | Answers to open questions 7-9 |
| 2026-12-10 | Item 7 proposed at the user's request: score the LLM on public RCAEval cases with a no-LLM rule baseline; open questions 7-9 | The demo figure alone is tuned on our own incidents; a paper needs an external, unseen set |
| 2026-12-10 | Second RCAEval RE2-SS run (30 cases, `--pause 15`) and a 3-case probe after the holdout are void: 29/30 and 3/3 LLM answers were Gemini 503 "high demand" on gemini-3.1-flash-lite. Rule 27/30 and 3/3 | Provider overload, not quota; LLM scoring on RCAEval and the holdout waits for the provider or a user decision on tier or model |
| 2026-12-10 | Spaced holdout 06:30-11:16 UTC, 8 faults, 30-minute gaps. Detection (fault windows only, no normal windows in the range): active IF F1 0.933 (7/8, missed queue_backlog), v3 candidates F1 1.000 (8/8), static 0.769, median/MAD 1.000. Correlation v3: incident with correct root for database_slowdown and cpu_spike only; high_latency and error_burst fell into an orders-api incident opened 06:25 from background orders-api IF warnings; database_load had a single anomalous IF window, so no incident (two adjacent windows needed); memory_pressure (payments) joined an orders-api incident via active dependency; queue_backlog not detected | Correlation, not the LLM, is now the main loss: an incident's root is its first member, background warnings of orders-api open incidents that absorb later faults, and a 6-minute fault can give one anomalous window. The active orders-api model also warns in normal windows (06:50, 07:40, 08:25, 09:25, 10:10), which this range cannot score because it has no labelled normal windows |
| 2026-12-10 | Item 9 (correlation v4) proposed with open questions 14-16; the branch with prompt v7 and the RCAEval benchmark goes to review first | The spaced holdout shows correlation, not the LLM, as the main loss; the folder refactor waits for this branch |
| 2026-12-10 | User approved item 9 with all three recommendations (root service recomputed on join, no absorption by lone-warning incidents, a single critical window opens an incident); implemented after `repository-layout-cleanup`, like item 8, and scored on a new spaced holdout | The refactor moves `demo/incidents.py`; doing item 9 first would conflict with it |
| 2026-12-11 | Correlation v4 implemented: root recomputed on join with the shared rule (`choose_root`, also used by the RCAEval baseline), dependency join only through a sustained member read from counting decisions, single critical window opens. Diagnostic replay on the 2026-12-10 holdout's stored decisions, in a rolled-back transaction: 6/8 faults in their own incident with the right root (v3: 2/8); misses are queue_backlog (not detected by the active model) and database_load (one warning window) | The replay uses the holdout that motivated the rules, so it is optimistic and is not the score; the score comes from a new spaced holdout |
| 2026-12-11 | Gemini probe: gemini-3.1-flash-lite answered again but took 6-13 s for a one-word reply, over the 12 s request timeout; gemini-3.5-flash-lite and gemini-flash-lite-latest answered in under 1 s. A model fallback list with a 20 s timeout was written and tested (314 tests) but is parked uncommitted (`git stash`), because of the next decision | Overload plus timeout explain the failed analyses; the fix is kept in case the external path is turned on |
| 2026-12-11 | User decision: external LLM connection off by default for reliability and security; the built-in finding is the product's suggestion. The LLM code stays, behind `INCIDENT_LLM_ENABLED` | Provider overload made suggestions unreliable, and no incident context should leave the system by default |
| 2026-12-11 | Engine scored read-only with `show_analysis_accuracy` on stored incidents: 8/11 on the past single-fault incidents (the LLM-free rule measured 9/11 on stored contexts before; the stored-membership path differs slightly), 3/4 on the 2026-12-10 holdout's unshared v3 incidents | Both sets informed the rule, so these figures are not the score; the next spaced holdout gives it |
| 2026-12-11 | Model comparison on the 11 past single-fault incidents, prompt v7, same day: gemini-3.5-flash-lite raw 9/11 and grounded 9/11 with 0 provider errors; gemini-3.1-flash-lite raw 6/11 (3 provider errors) and grounded 9/11 | If the external path is turned on, gemini-3.5-flash-lite is the better primary model: same accuracy, no overload errors, under 1 s per probe call. Tuned on these incidents, so optimistic |
| 2026-12-11 | User confirmed: the product no longer uses an external LLM API, for security and for measurable, repeatable suggestions. Suggestions come from Sentinel's own pipeline: the trained detection models flag the windows, correlation groups them and the built-in engine names the root and the checks. The external path stays switched off (`INCIDENT_LLM_ENABLED=false`); the parked provider fallback is not pursued | Security, reliability and a suggestion that can be scored the same way every time |
| 2026-12-11 | Why the 2026-12-10 holdout scored no normal windows: `_evaluable_labels` drops a normal window that starts within 60 minutes (`FAULT_HISTORY_EMBARGO`, the longest rolling feature) of any fault or recovery window, and with 30-minute gaps every pre-fault normal window fell inside the previous fault's embargo. The next holdout uses an 80-minute gap (limit raised from 60 to 90), and `show_analysis_accuracy` counts incidents matched to no experiment | False alarms must be measured before the v3 candidates are activated; the embargo itself is correct because rolling features carry a fault for an hour |

## Rules consulted

- `AGENTS.md`
- `CLAUDE.md` (security invariants: advisory, redacted LLM output; traceable decisions)
- `specs/README.md`
- `specs/memory-pressure-detection/` (activation approval and candidate scoring pattern)
