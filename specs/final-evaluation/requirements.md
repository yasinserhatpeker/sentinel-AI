---
slug: final-evaluation
title: Reproducible final evaluation of detection, incident separation and root-cause findings
author: Yasin Serhat Peker
area: ml
status: active
verification: full
created: 2026-12-11 10:25
updated: 2026-12-11 12:20
branches: feature/final-evaluation → core-development
---

# Reproducible final evaluation of detection, incident separation and root-cause findings

## Problem

The final milestone (24.12.2026) asks for scenario-based evaluation, limits and result tables,
and the paper needs figures a reader can trust. Today:

- **Detection** has a strong external validation (RCAEval 430 unseen cases, PetShop, protocol
  committed before the run, `docs/detection/external-validation.md`). Local live figures come
  from single 8-fault holdouts, so every rate rests on 8 cases and has no interval.
- **Root-cause findings** (the built-in engine, now the product's only suggestion) were measured
  on 11 past incidents and 30 RCAEval RE2-SS cases, both of which informed the rule. There is
  no score on data the rule has not seen, no ranking metric (AC@k) comparable with the RCA
  literature and no ablation showing which part of the rule matters.
- **Incident separation** (one fault, one incident, correct root) and false incidents were
  first measurable on 2026-12-10; false-alarm rates need the 80-minute-gap holdout running now.
- Results live in decision logs and chat; there is no single command that rebuilds the
  result tables from stored data and public archives.

## Scope

**In:**

1. **Frozen protocol, committed before any scored run:** versions (detector models, correlation
   v4, engine v1, feature schemas), data, splits, metrics and the exact commands. Any later
   change to the rule or models invalidates the run and needs a new one.
2. **Root-cause localization on public data:** the engine on every RCAEval case of all five
   archives (RE1-OB, RE1-SS, RE1-TT, RE2-SS, RE2-TT, 555 cases), no sampling, no LLM. Metrics:
   AC@1, AC@3 and Avg@5 over the engine's service ranking, with 95% bootstrap intervals, per
   archive, system and fault type. RE2-SS is reported apart as partly seen (30 cases informed
   the rule on 2026-12-10).
3. **Baselines and ablations on the same cases:** random ranking (expected value), "largest
   change only", "earliest change only", and the robust-score order, so the contribution of
   each part of the rule is visible.
4. **Repeated local live holdouts:** at least three 8-fault runs with 80-minute gaps on the
   frozen configuration (the first may be the run started 2026-12-11 if nothing changes
   before the freeze). Per run and pooled: detection precision, recall, F1 and false-alert
   rate for active models and baselines, detection delay, faults with their own incident,
   incident root and finding root correct, incidents without a fault per hour, with Wilson
   intervals for rates.
5. **One report command** that writes the result tables (Markdown and JSON) from stored local
   results and the public archives, read-only, so anyone can rebuild them.
6. **A limits section** in the report: proxies (RCAEval p90 latency, workload rate), short
   cases, a five-service demo topology, repeated workload patterns, what is not measured.

**Out:**

- Any external LLM call (decision 2026-12-11); past LLM figures may be cited as history only.
- New detectors, model retraining or tuning on the evaluation data.
- Running other RCA methods ourselves; published figures may be cited with their caveats.
- Production deployment.

**Existing behaviour preserved:**

- Product behaviour, models, correlation and the engine are unchanged by this spec, except a
  service ranking exposed by the engine for AC@k (the top of the ranking is the same root).
- Existing benchmark commands keep their output.

## Acceptance criteria

- [ ] The protocol file is committed before the first scored run, and every reported run
      names the protocol commit → `manual:review`
- [ ] The engine's ranking puts the current root first and is deterministic → `auto:test`
- [ ] RCAEval engine scoring covers all cases of the five archives with AC@1, AC@3, Avg@5,
      intervals, ablations and baselines, without network access → `auto:test` + `manual:cli`
- [ ] At least three frozen-configuration live holdouts are scored with the listed metrics and
      intervals → `manual:holdout`
- [ ] The report command rebuilds every table from stored data and archives, writes nothing to
      the database, and its output is committed under `docs/evaluation/` → `auto:test` + `manual:cli`
- [ ] The report states the limits and separates seen from unseen data → `manual:review`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/sentinel/incidents/root_cause_engine.py` | `rank_services` (the order `choose_root` already uses) |
| `backend/sentinel/detection/benchmarks/` | Engine-only RCAEval scorer over all cases; ablations and baselines |
| `backend/sentinel/management/commands/` | `benchmark_rcaeval_engine`, `final_evaluation_report` (read-only); `show_analysis_accuracy` counts own incidents |
| `docs/evaluation/` | Protocol, generated result tables, limits |

## Open questions

None. Resolved 2026-12-11 by the user, who accepted every recommendation:

1. **Number of live runs.** Three 8-fault runs with 80-minute gaps (24 faults), finishing by
   2026-12-15.
2. **Model configuration to freeze.** Decide activation of the v3 candidates from the
   2026-12-11 run, then freeze; if the candidates are activated, that run does not count
   towards the three.
3. **Published RCA baselines.** Cited from the RCAEval paper in a separate, clearly labelled
   table with the differences noted; no ranking claim against them.
4. **Past LLM figures.** Only in a short history note, not in the result tables.
