# Limits of the final evaluation

Spec: `specs/final-evaluation/`. This page lists what the result tables in `results.md` do
**not** show. A reader should weigh every figure against it.

## Detection

- **External figures measure the training method, not a deployed model.** On RCAEval and
  PetShop a model is trained per service from that dataset's own normal windows
  (`docs/detection/external-validation.md`). A SentinelAI artifact trained on local telemetry
  was never applied to another system.
- **Proxies.** RCAEval latency is p90, not p95; workload is a request rate, not a per-window
  count. PetShop has no CPU or memory fields.
- **Short cases.** RCAEval cases hold one or two five-minute windows on each side of the
  injection, and PetShop issues one normal and four fault windows. Per-service intervals are
  therefore wide.
- **The simple baseline is competitive.** On RCAEval the robust z-score baseline has a higher
  pooled F1 than the Isolation Forest (0.921 against 0.883) and wins three of four subsets. The
  model is clearly better only on PetShop (0.768 against 0.665).

## Live holdouts

- **One small system.** Five demo services, one workload generator and one machine. The
  eight fault types are injected by our own tool, each once per run. Three runs give 24 faults,
  so the intervals stay wide; one more miss moves a rate by about 4 points.
- **Runs are not fully independent.** The workload pattern repeats across runs, and the models
  were trained on normal data from the same environment (excluding labelled fault windows).
- **Window labels are coarse.** Labels are five-minute windows. A fault that starts late in a
  window, or a recovery that spills into the next window, shifts the counts by one window.
- **Normal windows are limited by the embargo.** Normal windows within 60 minutes after a fault
  are dropped, because the rolling features still carry the fault. The 80-minute gaps keep a
  few normal windows per fault; the false-alert rate rests on those.
- **False incidents are counted only inside the run range**, as incidents that started there
  and hold no experiment's fault. A real but unlabelled event in the demo would be counted as
  a false incident.
- **Some faults have little signal.** A queue backlog is only visible when the queue telemetry
  moves; a single warning window may not open an incident by design.

## Root cause

- **The rule was written with some of the data in view.** The engine rule (earliest
  meaningful change, then the largest change) was chosen while looking at 11 past single-fault
  incidents, 30 RCAEval RE2-SS cases (seed 7) and the 2026-12-10 holdout. Those sets are
  excluded or reported apart; the other four RCAEval archives and the new holdouts are unseen.
- **The RCAEval context is rebuilt, not the live pipeline.** For each case the benchmark builds
  the product's incident context from one-minute medians, with the case's own pre-injection
  minutes as normal. The live path uses five-minute features, the trained models and
  correlation instead. The benchmark therefore isolates the ranking rule.
- **Only the root service is scored.** The fault type, the evidence text, the confidence band
  and the next steps are not scored. Their usefulness to an operator was not measured.
- **One root per case.** Every case and holdout fault has one injected root. Concurrent faults
  and cascading failures with two causes are not tested.
- **A root that never changed counts as wrong at every k.** AC@k is computed over all cases,
  not only those where the true root shows a meaningful change.

## Comparisons with other work

- Published RCA methods were **not re-run**. Their figures are cited from the RCAEval paper in
  a separate table. Data subsets, preprocessing, metric windows and the number of candidate
  services differ, so no ranking claim is made.
- External LLM figures are history only (see `llm-history.md`). The product no longer calls an
  external LLM.

## Not measured

- Production scale, multi-tenant load and ingestion throughput.
- Time saved by operators, or the quality of the written explanation.
- Behaviour on real (not injected) incidents.
