# Final evaluation protocol

Spec: `specs/final-evaluation/`. This file is committed **before** the first scored run. Every
result names the commit of this file. A change to a model, the correlation rule, the engine
rule or a metric after that commit makes the earlier runs a different configuration: they are
reported apart, never pooled.

Status: **draft until the model freeze** (section 1 is filled from the 2026-12-11 holdout).

## 1. Frozen configuration

| Part | Version |
|---|---|
| Correlation | `incident-correlation.v4` |
| Root-cause engine | `sentinel-root-cause-engine.v1`, ranking `rank_services` |
| RCAEval engine scorer | `rcaeval-engine-score.v1`, context `rcaeval-incident-context.v1` |
| Feature schemas | `features.v2`; `features.v3` where a frozen model uses it |
| Detector per service | _filled at the freeze: active model version per service_ |
| External LLM | not used (`INCIDENT_LLM_ENABLED=false`) |

## 2. Data

**Public, offline (RCAEval, CC BY 4.0, Zenodo record 14590730).** Every case, no sampling.

| Archive | Bytes | MD5 | Seen before this protocol |
|---|---:|---|---|
| RE1-OB.zip | 30,966,778 | `47cce26ed24140e8974e68f9db2a5e9c` | detection development only, not root cause |
| RE1-SS.zip | 79,089,075 | `d2b15cbd3bb3cf6ec5f3cc65f7fac225` | no (root cause) |
| RE1-TT.zip | 279,663,965 | `48a26925ce47fd4bcfbedbae4f31475b` | no (root cause) |
| RE2-SS.zip | 245,629,018 | `bd747a8fc7c5be00c613e13fbf9dd74b` | **yes**: 30 cases (seed 7) informed the rule on 2026-12-10; reported apart |
| RE2-TT.zip | 2,801,345,134 | `a7fbcd1ada406067dcc50771ae398408` | no (root cause) |

**Local live holdouts.** `run_full_fault_holdout --gap-minutes 80`: eight faults (high
latency, error burst, database slowdown, queue backlog, CPU spike, database load, memory
pressure, task failure), 360 s each, 80 quiet minutes after each recovery so the normal
windows before the next fault fall outside the 60-minute feature embargo. Three runs on the
frozen configuration. The 2026-12-10 holdout and every earlier one are excluded: they
motivated correlation v4 and the engine rule.

## 3. Metrics

**Root cause, RCAEval.** The engine ranks the services that changed meaningfully. AC@k: share
of cases whose true root is in the top k (a root not ranked is a miss at every k). Avg@5: mean
of AC@1..AC@5. 95% percentile bootstrap over cases, 2,000 resamples, seed 20261211.
Ablations on the same contexts: earliest onset only, largest change only, robust score only.
Baseline: the expected AC@k of a random ranking of the case's services.

**Live holdouts, per run and pooled.**

- Detection, per method (active models, static threshold, Median/MAD; candidates if frozen):
  precision, recall, F1, false-alert rate over labelled normal windows, median detection delay
  (`show_model_scores --summary`).
- Incident separation: faults with an incident, faults with their own incident, incident root
  correct, finding root correct, incidents without a fault per hour (`show_analysis_accuracy`).
- Rates get Wilson 95% intervals; pooled counts are sums over runs.

## 4. Commands

```sh
cd backend
python manage.py benchmark_rcaeval_engine /data/rcaeval/RE1-SS.zip --subset RE1-SS --json RE1-SS.json
# … the same for RE1-OB, RE1-TT, RE2-SS, RE2-TT
python manage.py run_full_fault_holdout --gap-minutes 80
python manage.py show_model_scores --summary --start <run start> --end <run end>
python manage.py show_analysis_accuracy --start <run start> --end <run end>
```

## 5. What is not claimed

- No ranking claim against published RCA methods: their figures are cited apart, with the
  differences in data and preprocessing.
- RCAEval latency is p90 and workload a request rate, used as proxies for the product fields.
- The live topology has five services and one workload generator; repeated patterns across
  runs make the runs less independent than separate systems.
- Past LLM figures appear only in a history note.
