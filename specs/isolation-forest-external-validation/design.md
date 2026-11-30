---
slug: isolation-forest-external-validation
title: Isolation Forest external validation and advisory analysis
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-11-26 16:12
updated: 2026-11-26 16:12
---

# Design — Isolation Forest external validation and advisory analysis

## Approach

For local retraining, accept only windows with at least three source minutes and a physically valid, low HTTP error rate when observed. This is a health gate, not a fault-derived hyperparameter. At 100 or more clean rows, reserve the latest 20% for an independent normal-only validation; fit and calibrate on the earlier 80%. The public benchmark keeps its run-based split. Additional data comes only from the bounded real HTTP/queue workload and follows existing telemetry retention. New artifacts stay inactive until comparison; no schema migration or new egress is needed.

When clean local rows span enough days, reserve the newest complete UTC day blocks for normal validation and the preceding day blocks for threshold calibration; use only older days to fit. Purge 60 minutes of rows before each boundary to avoid overlap with rolling feature history. Keep the small-history window split as a documented fallback. This changes only new artifact training metadata, not the telemetry schema or public benchmark contract.

An opt-in varied workload profile rotates 20-minute periods with one, two, then three ordinary business transactions per cycle. The runner retains its duration and interval bounds, uses a fresh run ID, and never writes telemetry rows directly. This broadens normal request-rate coverage; it does not create independent labelled evaluation data.

Prospective local validation freezes active model versions and fault parameters before any new fault. The normal-training query excludes every service at timestamps labelled fault-active or recovering for any service in the same local environment. Run faults sequentially with a complete-window duration and recovery, collect actual telemetry through the existing worker, then review decisions and source metric values. No detector threshold is updated from these holdout outcomes.

Train per service on time-ordered known-normal windows. Reserve the newest normal windows for threshold calibration and report their alert rate independently of fitting diagnostics. Keep compact absolute metrics and a few relative changes; include time/dependency columns only when sufficiently observed. Persist selected feature names inside the artifact so old models use their own feature schema. Keep activation explicit. An offline adapter trains the same detector pipeline on disjoint public benchmark runs and evaluates held-out labelled runs without modifying local data; proxy metrics are reported as such. An optional Gemini `generateContent` adapter sends alias identifiers and numeric/technical evidence only, then validates and maps evidence IDs before persistence.

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: Existing local `TelemetryFeature` rows and model artifacts keep their current lifecycle. External datasets are downloaded only for offline evaluation and stay outside committed source. No dataset rows enter production tables. Incident analyses retain existing lifecycle.
- Migration required: no.

### Authentication and query visibility

- Status: `confirmed`
- Access mode and scope: Existing super-admin local train/activate and incident analysis endpoints retain explicit environment and service scope. External evaluation is a local management command, without a new HTTP endpoint.
- Denial behaviour: Existing 401/403/404 behaviour remains; malformed external files fail closed.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: Model training creates a versioned inactive artifact/row. Activation remains separate; offline evaluation makes no database writes. LLM analysis retains user-requested asynchronous task.
- Audit and safe logging decision: Model configuration records calibration metadata; errors contain stable codes, no raw telemetry or API keys.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: Current `features.v2` remains; detector artifact version changes. External adapter accepts allowlisted numeric fields, timestamps, service and labels only, with strict units and coverage reporting.
- Redaction and external-egress decision: Only the existing bounded numeric/technical incident context reaches an optional configured LLM provider. No raw messages, stack traces, URLs, arbitrary tags or dataset rows. Free-tier provider use requires an operator-provided key and is off by default.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: Existing active model is unchanged until explicit activation. Older artifacts retain their stored feature names. Offline evaluation cannot alter telemetry or model state. Provider request has size/response/time limits and no automatic remediation.

## Probe findings

- `backend/demo/detection/isolation_forest.py` fits 30+ dimensions to as few as 50 rows and calibrates the threshold on fit rows.
- Live local `inventory-api` active model has 96 training samples; other services have roughly 52–58, and evaluation outcomes vary by service and fault.
- Public benchmark metric names, units and sampling periods differ from SentinelAI; an adapter and coverage report are required before any F1 claim.
- Gemini's free tier has limited model access and provider-side content reuse according to its published pricing terms; no key is currently configured.

## API and data contract

- Model artifact: stored `feature_names`, `score_threshold`, upper guard limits, fit/calibration counts and dates, held-out normal alert count/rate. Older artifacts load without reinterpretation.
- External evaluation: local CLI takes the public RE1-OB archive and target service; reports mapped field coverage, normal/anomaly support, TP/FP/FN/TN and precision/recall/F1. Repetitions 1–3 normal windows fit, repetition 4 normal windows calibrate, and repetition 5 remains a labelled test. This evaluates the pipeline, not an incompatible local service artifact.
- LLM: `INCIDENT_LLM_PROVIDER=gemini` selects Google's REST API; absent configuration retains current provider behaviour. Result schema and evidence validation stay unchanged.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-11-26 | The requester authorized model improvement, outside-data testing and a free LLM integration. | This work is the active task; activation remains explicit. |
| 2026-11-26 | Use chronological normal calibration and independent external labels. | Prevent threshold leakage and misleading generalization claims. |
| 2026-11-26 | Activate version 1.3.0 for notifications-api, orders-api and payments-api after comparing unambiguous local fault labels. | All three improved true-positive counts without increasing false positives on the reviewed windows; inventory-api and reporting-worker remain unchanged. |
| 2026-11-26 | Exclude sparse and high-error windows from version 1.4.0 training, and reserve a separate chronological normal validation segment when enough rows exist. | The local candidate pool contained impossible error rates and incomplete windows; validation checks false-alert behaviour without reusing the threshold-calibration segment. |
| 2026-11-26 | Activate 1.4.0 for payments, notifications and reporting only. | Retrospective fault review improved payments and reporting, held notifications steady, and showed a new false alert for orders; inventory did not improve. |
| 2026-11-26 | Leave all version 1.5.0 day-split candidates inactive. | Independent normal-day alert rates varied from 2.2% to 8.9%; local fault evidence did not improve, and inventory gained a false alert. |
| 2026-11-26 | Rotate bounded real workload intensity for the next collection run. | More windows from one fixed transaction rate do not provide enough normal operating diversity. |
| 2026-11-26 | Exclude cross-service fault windows from normal evaluation controls. | The sequential prospective faults can affect dependent services, so a generated normal label for another service is not clean negative evidence. |
| 2026-11-27 | Keep the three new normal-data candidates inactive after a second prospective fault round. | Both frozen active and inactive candidate models detected the same three fully measured new fault windows; the new candidate fit still contained only 62 historical normal rows per service. Additional post-recovery clean controls and an independent later normal day are needed before an activation decision. |
| 2026-11-27 | Add a read-only normal-data growth gate using the existing chronological splitter. | Local sleep gaps leave the newest day too small for a separate validation segment; the gate makes fit-day, calibration-day and validation-day support visible before any retraining. Fault experiments remain excluded from normal training. |
| 2026-11-27 | Embargo 60 minutes after every local fault/recovery label across services. | Version 2 features retain up to 12 preceding five-minute windows. A nominally normal window immediately after a fault can still encode its metrics; using it in fit or validation would contaminate the split. |
| 2026-11-27 | Retire three same-day provisional candidates and keep active models unchanged. | The candidates raised more alerts on nominal normal validation windows; after the rolling-history embargo, the pre-registered normal-data gate is closed. |
| 2026-11-27 | Add a read-only feature and data-quality audit while traffic collection continues. | Show missing five-minute windows, per-field missingness, observed traffic periods, actual active artifact inputs and the current chronological fit preview without training or activating a model. Keep the existing feature selection logic unchanged. |
| 2026-11-28 | Repair bounded local telemetry gaps from real retained events and report complete-window freshness. | Beat processes one recent minute/window per tick and does not replay missed ticks after host sleep. An explicit, bounded local-only repair recomputes only incomplete minute aggregates and absent/partial five-minute features; complete historical features and detector decisions remain untouched. A read-only freshness check distinguishes recent raw traffic from lagging complete features. Never synthesize observations or mark a partial window complete. |
| 2026-11-27 | Build a read-only same-window detector comparison. | Restrict to completed local fault experiments after the active model was activated and the optional candidate artifact existed, full-source labelled windows, and the intersection of persisted active/rule decisions. Score an explicitly named trained candidate in memory on those same rows, without writes. Report dropped support and null metrics when denominators are absent; never score an old fault as a fresh candidate holdout. |
| 2026-11-27 | Continue varied traffic into 28 November and add a read-only, gated feature-variant comparison. | A follow-on bounded workload begins when the current container exits. The three preregistered variants may be selected on fit rows, but fitting and calibration-alert comparison are blocked until the chronological clean-data gate passes. Validation rows and new faults remain untouched for candidate selection. |

## Rules consulted

- `AGENTS.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`
- `backend/.ai/testing.md`
- `backend/.ai/queryset-authorization.md`
