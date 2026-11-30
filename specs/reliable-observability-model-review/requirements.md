---
slug: reliable-observability-model-review
title: Reliable observability and model review
author: Yasin Serhat Peker
area: platform
status: active
created: 2026-11-28 09:47
updated: 2026-11-28 09:47
branches: [core-development]
verification: [auto:backend-tests, auto:frontend-build, manual:live-collection]
---

# Requirements — Reliable observability and model review

The requester explicitly approved work on five application-wide improvements on 28 November 2026: durable telemetry gap recovery and visible data health, a fixed same-window detector comparison, controlled candidate promotion, evidence-linked incident explanations, and honest UI result support.

## Acceptance criteria

1. The local pipeline repairs missed completed minute/feature windows from retained real events, within a bounded lookback, without creating traffic or changing complete historical feature decisions. Retried work is idempotent.
2. An authenticated, environment/service scoped quality endpoint reports raw and complete-feature freshness, missing/complete five-minute windows and bounded missing metric counts. The dashboard shows stale/partial data clearly.
3. A read-only report identifies common labelled windows and all method support counts for active Isolation Forest, eligible candidate variants, Static Threshold and Median/MAD. Later normal days and fresh fault holdouts are never used to tune variants.
4. Model promotion remains explicit and versioned. A candidate cannot be promoted based solely on training/calibration or a tiny labelled set; a shadow comparison and a human reviewable gate report precede activation.
5. Incident context correlates metric decisions with bounded log/span/deployment evidence by shared identifiers and time, and advisory LLM output retains evidence references, alternatives and inspectable limitations.
6. Model/evaluation views show active version, support denominators, false alarms, missed faults, detection delay and data age where available. Empty or undersupported metrics are not presented as conclusive quality claims.
7. Once the chronological clean-data gate opens, the preregistered feature variant selected on fit/calibration days can be saved as an inactive candidate. The held-out normal day and future fault experiments remain evaluation-only; training never activates it.

## Scope

Local demo environment only for repair and controlled faults. No migration, external data upload or automatic model activation. Existing Gemini integration remains optional and advisory.

## 29 November extension — queue peak integrity

The user approved correcting a demonstrated queue feature loss and running a new, separate queue holdout. Preserve historical `features.v2` rows, decisions and active models. Add `features.v3` rows from retained real aggregates, using each minute's maximum queue depth/age; train only an inactive v3 reporting candidate, compare it against the active v2 model on identical future windows, and require measured queue evidence before crediting a fault detection. Continue collecting clean controls and distinct fault kinds without auto-promotion.
