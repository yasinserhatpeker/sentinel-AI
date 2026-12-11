---
slug: fault-separation-analysis-accuracy
title: One incident per fault, working queue and CPU signals, and measured root-cause accuracy
author: Yasin Serhat Peker
area: ml
status: active
verification: full
created: 2026-12-10 08:56
updated: 2026-12-10 12:14
branches: feature/fault-separation-analysis-accuracy, feature/llm-causal-grounding → core-development
---

# One incident per fault, working queue and CPU signals, and measured root-cause accuracy

## Problem

A code and data review on 2026-12-10 found five weaknesses. Together they mean neither the
model's incidents nor the external LLM's root-cause suggestions can be measured today.

1. **Separate faults merge into one incident.** All eight faults of the 2026-12-09 holdout
   (12:10–13:31 UTC, five services) joined incident `07fe23f6`, which ran from 10:55 to
   13:30 UTC with root service `notifications-api`. A new anomaly joins any open incident
   whose services include the same service or a direct dependency within 15 minutes
   (`backend/demo/incidents.py`, `CORRELATION_WINDOW`). The holdout starts a fault every
   10 minutes, and an incident resolves only after 3 quiet windows (15 minutes), so the
   incident never closes. Over all 132 completed experiments, 85 landed in an incident and
   the incident's root service matched the injected service only 23 times.
2. **Root-cause accuracy cannot be measured.** The LLM analysed the merged incident once
   and its text named a service that was not the one under test. Of 41 analyses linked to
   experiments, 18 name the injected service, but this mostly reflects the merging, not the
   LLM. The output has no structured root-service field to score.
3. **The active models never see queue growth.** `features.v2` takes `queue_depth_max`
   from each minute's `last_value` (`telemetry_pipeline/features.py`). The queue drains
   inside the minute, so the value is 0 even during a backlog. In the 12:45 UTC
   reporting-worker window the minute maximum was 30, `features.v3` stored 30, and
   `features.v2`, which the active 1.6.0 models use, stored 0.
4. **The CPU fault does not show as CPU.** `cpu_spike` burns 400 ms per request, and
   `runtime.cpu.usage` is measured per request in `demo-services/common/middleware.py`.
   Yet orders-api `cpu_average` fell to 0.02% during the 12:55 UTC fault window (3.3% the
   window before). The cause is not known yet. Demo traffic is about 6 requests a minute.
5. **The LLM call is not deterministic.** Neither the Gemini nor the OpenAI request sets
   a temperature, so the same incident can get different suggestions. The OpenAI path has
   no response schema, only an instruction. An output that fails validation fails the
   analysis at once; retries only cover transient provider errors.
6. **The LLM gets raw numbers without a reference point.** (Added and approved 2026-12-10.)
   The provider context lists each anomalous window's metric values, but not what is
   normal for that service, not which metrics deviated, not when each service started to
   deviate, and not which service calls which. The model therefore names the most dramatic
   number. In the 2026-12-10 holdout one analysis of a five-service incident blamed
   inventory-api database time for all five faults, and a next step asked for failed tasks
   on orders-api, which runs no tasks. A suggestion also stays frozen when the incident
   later grows.

## Scope

**In:**

- An evaluation holdout mode that leaves enough quiet time between faults for each one to
  open and close its own incident and leave scorable normal windows.
- A correlation rule (new version) that stops a stale incident from absorbing a fresh
  anomaly in another service.
- Queue depth that reflects the minute peak in the features the active models use.
- Investigation of the CPU measurement, then a fix to the measurement or the fault.
- Deterministic LLM requests (temperature 0), a response schema on both providers, one
  retry on invalid output, and a structured `root_service` field in the result.
- A read-only command that scores stored incidents and analyses against fault ground truth.
- (Item 6) A grounded provider context: per window, the metrics that deviated
  from the service's own normal windows with their normal value and robust score; the
  minute each service started deviating, relative to the incident start; and the aliased
  dependency edges. A fixed list of checks per signal type that next steps draw on.
  Consistency checks on the answer, and a visible "incident changed since this analysis"
  state.
- (Item 7, approved 2026-12-10) A read-only command that scores the
  LLM root-cause answer on public RCAEval cases it has never seen, beside a no-LLM rule
  baseline, so the paper's figure does not come only from the demo the prompt was tuned on.
- (Item 8, approved 2026-12-10; implemented after `repository-layout-cleanup`) A deterministic root-cause engine that
  works without any LLM: it picks the root service with the cause-effect rule, lists the
  checks for that service's deviating signals and writes the finding from fixed Turkish and
  English templates with evidence IDs. The LLM becomes an optional explanation layer on top.
  External LLM calls are off by default (`INCIDENT_LLM_ENABLED`, user decision 2026-12-11):
  with the switch off no incident context leaves the system and the dashboard offers no
  request action.
- (Item 9, approved 2026-12-10; implemented after `repository-layout-cleanup`) Correlation v4:
  the spaced holdout put only 2 of 8 faults in their own incident with the right root
  service. An incident's root service is chosen by evidence, not by the first member;
  background warnings of one service cannot absorb an unrelated later fault; a single strong
  window can open an incident.

**Out:**

- New detectors, model families or fine-tuning (project invariant: no self-hosted models).
- Production deployment, alerting or automatic remediation.
- Raising demo traffic volume, unless the CPU investigation shows it is the cause.
- Activating retrained models without the user's separate approval.

**Existing behaviour preserved:**

- Isolation Forest decides first; static threshold and Median/MAD remain fallbacks.
- LLM output stays advisory, redacted, bounded and cited with existing evidence IDs only.
- Existing incidents, analyses and stored decisions are not rewritten.
- `run_full_fault_holdout` keeps its current spacing unless the new mode is chosen.

## Acceptance criteria

- [ ] A holdout in the new spacing mode produces one incident per fault: for each of the
      eight experiments, the incident containing its fault window has the injected service
      as its root service and contains no other experiment's fault window → `auto:test`,
      `manual:api`
- [ ] The new spacing leaves at least one scorable normal window per service in
      `show_model_scores --summary` → `manual:api`
- [ ] Correlation tests: an anomaly in a dependent service joins the incident while its
      root service is still anomalous, and opens a new incident once the root service has
      been quiet for the configured windows; the incident records the new correlation
      version → `auto:test`
- [ ] A minute whose queue peaked above 0 gives a `queue_depth_max` above 0 in the
      features the active models read → `auto:test`
- [ ] A `cpu_spike` window shows a measured CPU rise of at least the comparison rule's
      5 points over the window before, or the spec records why CPU cannot be measured in
      the demo and what replaces it → `manual:api`
- [ ] Both provider requests set temperature 0 and a response schema; a schema-invalid
      first answer is retried once and then fails with the existing code → `auto:test`
- [ ] Analysis results carry `root_service`, validated to be one of the incident's
      services, under a new prompt version → `auto:test`
- [ ] The accuracy command reports, per fault type and overall: incidents found,
      root-service matches and LLM `root_service` matches, using stored data only →
      `auto:test`, `manual:api`
- [ ] The provider context carries, per decision, only the deviating metrics
      with normal value and robust score, a relative onset minute per service and aliased
      dependency edges; it contains no exact timestamps or real names and stays within the
      existing size cap → `auto:test`
- [ ] An answer is rejected and retried once when its `root_service` has no
      cited evidence of that service, or when a next step names a service outside the
      incident → `auto:test`
- [ ] An analysis older than the incident's last membership change is shown as
      outdated with a request-again action → `auto:test`
- [ ] On the spaced holdout, LLM `root_service` matches the injected service in
      at least 6 of 8 single-fault incidents → `manual:api`
- [ ] Backend and frontend suites pass → `auto:test`
- [ ] CI checks `backend`, `frontend` and `runtime-smoke` pass → `auto:check`

- [ ] (Item 7) `benchmark_rcaeval_llm` scores LLM `root_service` (top-1) on a
      seeded, stratified sample of RCAEval cases, with the raw and grounded context and a
      no-LLM rule baseline on the same cases; it needs `--confirm-external-calls`, caps calls
      per run, writes nothing and sends only aliased, bounded context → `auto:test`
- [ ] (Item 7) One recorded run per archive RE1-OB, RE1-SS, RE1-TT, RE2-SS, RE2-TT with the
      frozen prompt, in the decision log → `manual:cli`

- [x] (Item 8) With no LLM provider configured, every incident shows a finding: root
      service, reason with values and normal, checks per deviating signal, affected callers
      and cited evidence IDs; the same incident always gives the same finding → `auto:test`
- [ ] (Item 8) The engine's root service is scored by `show_analysis_accuracy` and
      `benchmark_rcaeval_llm` beside the LLM, on holdouts it was not tuned on → `manual:cli`
- [ ] (Item 8) When the LLM is enabled it may explain and add alternatives but cannot
      replace the engine's root service; a disagreement is shown as an alternative → `auto:test`
- [ ] (Item 9) An incident's root service follows the earliest meaningful own-signal
      deviation as members join, with a timeline event citing decision IDs → `auto:test`
- [ ] (Item 9) An incident of lone warnings does not absorb a new service's fault, and a
      single critical window opens an incident → `auto:test`
- [ ] (Item 9) On a new spaced holdout, more faults get their own incident with the right
      root service than the 2/8 of 2026-12-10, with normal windows in range → `manual:holdout`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/sentinel/incidents/correlation.py` | Correlation rule and version `incident-correlation.v4` (was `backend/demo/incidents.py`, v3) |
| `backend/sentinel/incidents/root_cause_engine.py` (items 8, 9) | Shared root-service rule `choose_root` and `incident_root`; finding builder `incident_finding`, check catalogue and `tr`/`en` templates |
| `backend/sentinel/views/incidents.py`, `incidents/analysis.py` (item 8) | Detail serves `finding` and `analysis_enabled`; `INCIDENT_LLM_ENABLED` gate on the request action and the task |
| `frontend/src/incidents/suggestion.ts`, `IncidentWorkspace.vue` (item 8) | Built-in finding shown by default; request action only when external suggestions are on |
| `backend/demo/telemetry_pipeline/features.py` | Queue peak in the active feature schema (see design) |
| `backend/demo/detection/` | Retraining on the corrected features, as a candidate only |
| `backend/demo/incident_analysis.py` | Temperature, schemas, retry, `root_service`, prompt `v5` |
| `backend/demo/management/commands/run_full_fault_holdout.py` | `--gap-minutes` spacing mode |
| `backend/demo/management/commands/` | New read-only `show_analysis_accuracy` |
| `demo-services/common/middleware.py` | Only if the CPU investigation requires it |
| `frontend/src/analysis/types.ts` | Optional `root_service` on the analysis result |
| `backend/demo/incident_analysis.py` (item 6) | Context `root-cause-context.v3`, provider context v3, check catalogue, consistency checks, prompt `v6` |
| `frontend/src/components/` (item 6) | Outdated-analysis notice and request-again action |

## Open questions

None. Resolved 2026-12-10 by the user, who accepted every recommendation:

1. Correlation: change the product rule (v3) and also space evaluation faults.
2. Spacing: a 30-minute gap is acceptable for evaluation holdouts.
3. Queue features: move the active models to `features.v3` through candidates; activation
   still needs a separate approval.
4. LLM re-runs on past incidents: no. The accuracy command uses stored results only.

Resolved for item 6, 2026-12-10, by the user, who accepted both recommendations:

5. Should the backend also send its own ranked root-service candidate (earliest onset
   with an own-signal deviation)? Recommendation: no. Send the facts (deviations, onset,
   edges) and let the model reason. A sent ranking would make the LLM copy the rule, and
   the accuracy figure would measure the rule, not the LLM. Answer: no ranking is sent.
6. Should an offline command re-run the new prompt on stored contexts of the spaced
   holdout, to compare v5 and v6 without waiting for new incidents? It calls the
   external provider (about 16 calls). Answer: yes, as a manual, explicit command that
   never writes analyses. This reverses answer 4 for this command only.

Resolved for item 7, 2026-12-10, by the user, who accepted all three recommendations:

7. Window size for RCAEval. RE2 cases have only 12 minutes before injection, which gives
   two 5-minute windows, too few for a baseline. Recommendation: 1-minute windows for this
   benchmark only; the baseline is the case's own pre-injection minutes (at least 10).
8. Call graph. The simple metric files carry no call edges. Recommendation: score without
   `calls` as the main figure, and add a second run with the published architecture graphs
   of Online Boutique, Sock Shop and Train Ticket only if the first run shows a need.
   Hand-made edges would be our assumption, not the dataset's.
9. Sample size and cost. RE1 and RE2 hold several hundred cases. Recommendation: at most
   60 cases per run, stratified by root service and fault type with a fixed seed, two calls
   per case (raw and grounded). The data is public (CC BY 4.0), so the free provider tier
   is acceptable here; it stays unacceptable for customer data.

Resolved for item 8, 2026-12-10, by the user, who accepted all four recommendations:

10. Where the finding lives. `IncidentAnalysis.requested_by` is required, so storing an
    automatic finding would need a model change and a migration. Recommendation: compute
    the finding on read from the stored decisions and the engine version; it is cheap and
    deterministic, needs no model change, and stays traceable to the decision IDs.
11. What the LLM sees. Recommendation: the grounded context plus the engine's root service
    and reason; it writes the explanation and alternatives but its `root_service` must equal
    the engine's, or the answer is shown with the LLM view as an alternative. The independent
    LLM answer stays measurable offline with `compare_analysis_context` and
    `benchmark_rcaeval_llm`. This reverses answer 5 (no ranking sent) for the product path only.
12. Confidence. Recommendation: from the margin between the top two candidate services
    (strength of change and onset order), in three bands shown as words, not a percentage.
13. Rule changes. Recommendation: the engine ships with today's rule (rule 9/11 on past
    incidents, 27/30 on RCAEval RE2-SS); any later rule change is scored on a new holdout
    or a new RCAEval seed, never on the cases that motivated it.

Resolved for item 9, 2026-12-10, by the user, who accepted all three recommendations:

14. Root service. Recommendation: recompute `root_service` on every join with the same
    rule as item 8 (earliest onset of a meaningful own-signal deviation, then the largest
    change), instead of keeping the first member. The incident keeps its ID; the change is
    a timeline event with the decision IDs.
15. Absorption. Recommendation: a service joins an open incident through a dependency only
    when the incident has a critical member or at least two anomalous windows in the last
    15 minutes; an incident made of lone warnings cannot absorb a new service, which opens
    its own incident.
16. Single-window faults. Recommendation: a single critical counting anomaly opens an
    incident without the second adjacent window; a warning still needs two. Scored on a
    new spaced holdout, never on the 2026-12-10 one that motivated it.
