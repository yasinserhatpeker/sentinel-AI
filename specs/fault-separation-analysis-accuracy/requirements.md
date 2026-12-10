---
slug: fault-separation-analysis-accuracy
title: One incident per fault, working queue and CPU signals, and measured root-cause accuracy
author: Yasin Serhat Peker
area: ml
status: active
verification: full
created: 2026-12-10 08:56
updated: 2026-12-10 09:18
branches: feature/fault-separation-analysis-accuracy → core-development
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

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/incidents.py` | Correlation rule and version `incident-correlation.v3` |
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
