---
slug: external-holdout-validation
title: Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data
author: Yasin Serhat Peker
area: ml
status: done
created: 2026-12-05 11:12
updated: 2026-12-05 14:10
---

# Design — Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data

## Approach

1. **Data.** Download `RE1-SS.zip` (79.1 MB), `RE1-TT.zip` (279.7 MB), `RE2-SS.zip`
   (245.6 MB) and `RE2-TT.zip` (2.8 GB) from Zenodo record 14590730
   (DOI 10.5281/zenodo.14590730, CC BY 4.0) into a folder outside the repository, and check
   the published MD5 sums. Each download needs the user's approval. RE2 archives also hold
   logs, which are not read.
2. **Adapter.** The archive prefix and the metric file name come from `--subset`:
   `simple_data.csv` for RE1-SS and RE1-TT, `simple_metrics.csv` for RE2-SS and RE2-TT,
   `data.csv` for RE1-OB. The service list is read from the case folder names. Column mapping is
   unchanged: `<service>_cpu`, `_mem`, `_workload` or `_load`, `_latency-90` or
   `_latency`. Memory is converted from bytes to MB, latency from seconds to ms, as today.
3. **Windows.** Unchanged: five-minute windows aligned to the injection time, medians of
   one-second samples, at least 180 samples per window and 150 per field. Windows before
   injection are normal, windows after injection are faults.
4. **Training windows.** For a service S, normal windows are the pre-injection windows of
   S in every case of the training repetitions, whichever service is the root. Before
   injection the whole system runs normally, so these labels are certain. Post-injection
   windows of non-root services are never used: propagation may affect them and they have
   no label. The default RE1-OB mode keeps today's behaviour (only S's own cases).
5. **Splits (frozen before the test).**
   - Default (today): fit on normal windows of repetitions 1–3, calibrate on repetition 4,
     test repetition 5.
   - `--rotate` with five repetitions (RE1): fold k tests repetition k, calibrates on
     repetition (k mod 5) + 1 and fits on the other three.
   - `--rotate` with three repetitions (RE2): fold k tests repetition k, calibrates on
     repetition (k mod 3) + 1 and fits on the remaining one.
   - Folds split by repetition number across all services. Results are summed over folds.
     Each case is tested once.
6. **Measures.** Root-service F1, precision and recall use S's own cases (their fault
   windows and their pre-injection windows), comparable to the RE1-OB report. The
   false-alert rate over the pre-injection windows of every test case is reported
   separately.
7. **PetShop.** Source: `github.com/amazon-science/petshop-root-cause-analysis`
   (archived read-only on 2025-11-11, last commit `2e96f93`, dataset CC BY 4.0). Folders
   `low_traffic`, `high_traffic`, `temporal_traffic1`, `temporal_traffic2`, each with
   `noissue/metrics.csv` and `train/issue_<n>/` and `test/issue_<n>/` folders holding
   `metrics.csv` and `target.json`. The injection time is `target.timestamp` (epoch
   seconds) and the root is `root_cause.node`. Metrics are per node in five-minute windows,
   with a three-row header (node, metric, statistic) and an empty `unix_timestamp` row,
   which the reader skips. The index is epoch seconds and is taken as the window start.
   - Mapping: requests `Sum` (else `Average`) → `request_count`, the highest available
     latency quantile up to p95 (else the average) in ms → `latency_p95_ms`,
     `1 − availability` → `error_rate`. Availability is read as a percentage when any
     no-issue value is above 1, otherwise as a fraction. The scale is reported. No CPU,
     memory, database or queue fields. Availability is the dataset's own error measure, so
     this mapping follows the local feature meaning and is not a tuning choice.
   - Model: one Isolation Forest per root-cause node and traffic scenario. Fit and calibrate
     on the no-issue period, split chronologically 80 / 20.
   - Test: every issue of that node. Windows before the injection timestamp are normal, the
     window that contains it and later windows in the issue file are faults. All 68 issues
     are scored, because the method uses no issue for training. Results are also shown for
     the authors' test split.
   - Issue files are short: the sample `low_traffic/test/issue_0` has five windows with the
     injection inside the second, so one normal and four fault windows. Pre-injection
     windows per issue are therefore few, and precision rests mostly on the fault windows.
     The no-issue false-alert behaviour is covered by the calibration alert rate.
   - Resolved by the structure dry run (2026-12-05): the no-issue period gives 471 / 118
     (low and high traffic) and 1321 / 331 (temporal) fitting / calibration windows per node,
     and every issue file holds one normal and four fault windows.
8. **Reporting additions (no model change).** Every extended report also gives:
   - per-fault-type precision, recall, F1 and detected cases (RCAEval fault from the case
     folder name, PetShop fault from the reproduction module in `target.json`);
   - case-level detection: a test case is detected when at least one of its fault windows
     alarms; the delay is the index of the first alarmed fault window × 5 minutes; cases with
     a pre-injection alarm are counted;
   - a baseline: per-field robust z-score (median, 1.4826·MAD) fitted on the same normal
     windows, threshold on max |z| calibrated like the model (higher of the fit and
     calibration 1 − contamination percentiles);
   - a 95% bootstrap interval of window F1, resampling whole test cases (1000 samples,
     seed 42).
9. **Two pre-registered variants.** Variant A is the current method (contamination 0.05).
   Variant B uses the contamination chosen on RE1-OB only, before any independent run:
   candidates 0.01, 0.02, 0.05 and 0.10; `--rotate` on the five RE1-OB services; choose the
   highest mean window F1 over the services; ties go to the lower mean all-case false-alert
   rate. If 0.05 wins, only variant A is run. Both variants are frozen in one commit before
   the first independent run. RE1-OB remains exploratory and is never reported as
   independent.
10. **Single final run.** The protocol is committed first. Then the final run is executed
   once per subset and recorded verbatim. A later change needs a new, unseen test set.

### Window counts (structure dry run, 2026-12-05, no scoring)

| Subset | Cases | Normal windows, all cases | Fit / calibration per fold | Root-service test windows per service (normal + fault) |
|---|---|---|---|---|
| RE1-SS | 125 | 125 (1 per case) | 75 / 25 | 25 + 25 |
| RE1-TT | 125 | 225 | 135 / 45 | about 45 + 45 (44 fault for ts-order-service) |
| RE2-SS | 90 | 180 (2 per case) | 60 / 60 | 36 + 36 |
| RE2-TT | 90 | 180 (2 per case) | 60 / 60 | 36 + 36 |

All four fields map for every service. RE1-TT cases hold one or two complete windows on
each side of the injection, so its exact per-service normal count is printed by the final
run.

| PetShop scenario | No-issue windows (span) | Fit / calibration | Issues (train + test) | Windows per issue |
|---|---|---|---|---|
| low_traffic | 589 (2.0 days) | 471 / 118 | 8 + 18 | 1 normal + 4 fault |
| high_traffic | 589 (2.0 days) | 471 / 118 | 8 + 18 | 1 normal + 4 fault |
| temporal_traffic1 | 1652 (5.7 days) | 1321 / 331 | 2 + 6 | 1 normal + 4 fault |
| temporal_traffic2 | 1652 (5.7 days) | 1321 / 331 | 2 + 6 | 1 normal + 4 fault |

68 issues in total, five root nodes, all three PetShop fields map for every node. The
`PetSearch_AWS::ECS::Fargate` issues are all in the authors' train split.

The trainer needs at least 40 fitting and 10 calibration windows. Using only a service's own
cases would give 15 / 5 (RE1-SS) and 30 / 10 (RE1-TT), which fails. The all-case
pre-injection false-alert measure adds about five times more normal test windows.

Case lengths come from the Hugging Face `cases` index of the same dataset. Exact counts are
confirmed by the first dry run on structure (no scoring).

## Blocking decisions

### Data ownership and retention

- Status: `confirmed`
- Scope, source and retention/deletion behaviour: Public RCAEval archives and the PetShop
  repository (both CC BY 4.0) are stored outside the repository and deleted by the user when the study ends. Nothing is
  written to the database or committed.
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: offline management command, no API or dashboard change`

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: none. The command reads an archive and prints a JSON report.
- Audit and safe logging decision: The report contains only aggregate counts and metric
  names from a public dataset.

### Telemetry contract and privacy

- Status: `confirmed`
- Schema/version and cardinality controls: No telemetry schema change. External rows are
  mapped in memory to the existing feature names.
- Redaction and external-egress decision: Only downloads from zenodo.org and github.com.
  Nothing is uploaded.

### Operational safety

- Status: `not_applicable: no fault injection, no model activation, read-only`

## Probe findings

- `backend/demo/detection/rcaeval_benchmark.py` — the archive prefix `RE1-OB/` is
  hard-coded. The split tests repetition 5 only.
- Zenodo ZIP previews — RE1-SS and RE1-TT use the same `<service>_<fault>/<n>/data.csv` and
  `inject_time.txt` layout as RE1-OB, plus an unused `simple_data.csv`.
- Hugging Face samples (2026-12-05, one case each, outside the repository) — RE1-SS and
  RE1-TT use `<service>_cpu`, `_mem`, `_workload`, `_error`, `_latency-50`, `_latency-90`.
  Latency values look like seconds (TT median p90 0.79 s), and memory like bytes. RE1-OB
  uses `_load` and `_latency`. The existing fallbacks cover both namings.
- Case lengths — RE1-SS ~12 min (6 min normal), RE1-TT ~16 min (8 min normal), RE2 24 min,
  sampled every second.
- `fit_isolation_components` — raises `model_training_insufficient_samples` below 40 fitting
  or 10 calibration rows.
- PetShop README and paper (arXiv 2311.04806v2) — 68 issues across five root-cause nodes
  and three traffic scenarios, ground truth in `target.json`, metrics over five-minute
  windows, latency in ms, availability = 1 − errors / requests. The series length per issue
  and the no-issue duration are not stated.
- PetShop repository pages and one sample issue (read 2026-12-05, nothing downloaded) —
  layout, `target.json` keys and the metrics header as described in step 7. The
  `low_traffic` scenario has 8 train and 18 test issues.
- Zenodo RE2-SS preview — `RE2-SS/<service>_<fault>/<1-3>/` with `metrics.csv` (~6.8 MB),
  `simple_metrics.csv`, `inject_time.txt`, `logs.csv` (~17 MB) and small metadata files.
  The RE2-TT preview reports too many files to list.
- Structure dry run (2026-12-05, archives checked against the Zenodo MD5 sums) — RE2-TT has
  the RE2-SS layout (30 case folders × 3 repetitions). In RE1-SS, RE1-TT and RE2,
  `data.csv` and `metrics.csv` use raw Prometheus/Istio names such as
  `carts_container-cpu-usage-seconds-total`. The `simple_*` files hold the same values
  under `<service>_cpu`, `_mem`, `_workload`, `_latency-90`. On the first 100
  pre-injection rows of two cases the values were identical to `container-cpu-usage-seconds-total`,
  `container-memory-usage-bytes` (bytes), `istio-request-total` and `istio-latency-90`
  (seconds). The adapter therefore reads the `simple_*` files. This is a structure change
  only; no label or score was read.
- PetShop issue files all hold five windows with one pre-injection window. Precision on
  PetShop therefore rests on very few normal windows and is reported with that caveat.

## Rejected alternatives

| Option | Why not |
|---|---|
| Overlapping (sliding) five-minute windows | More windows, but strongly correlated, which overstates certainty |
| One-minute windows | Changes the method under test, and local models use five-minute features |
| Re-using RE1-OB as the final test | Already inspected during development |
| One model per system across services | Changes the method under test |
| Hugging Face Parquet copy | Needs a new backend dependency. The Zenodo CSVs work with the current adapter and carry the DOI |
| Training only on a service's own cases | Too few windows on short cases, the trainer refuses |
| Mapping the `error` column | Changes the method under test (user decision, 2026-12-05) |
| RE2-OB as independent data | Same system as the development set (user decision, 2026-12-05) |

## API and data contract

- Endpoint(s): none.
- Command: `benchmark_petshop <dataset-folder> --scenario <low_traffic|high_traffic|temporal_traffic1|temporal_traffic2> (--node <name> | --structure-only)`.
- Command: `benchmark_rcaeval <archive> --service <name> [--subset RE1-OB|RE1-SS|RE1-TT|RE2-SS|RE2-TT] [--rotate] [--structure-only]`.
- `--structure-only` counts cases, windows and mapped fields and never fits or scores.
- Report: existing fields plus `subset`, `case_pool`, `folds`, `all_case_normal_windows`,
  `all_case_false_alerts`, `all_case_false_alert_rate`. With rotation, fit and calibration
  counts are summed over folds and `calibration_alert_rate` is the fold mean.
- Compatibility: defaults reproduce today's RE1-OB report with exactly the same fields.

## Impact analysis

- Changed: the external benchmark module and its command, tests, one doc.
- Possibly affected: none at runtime. The command is not used by Celery or the API.
- Risk: results may be weak on some services. They are reported as measured.
- Recommendation: freeze the protocol, then run once.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-05 | Use RE1-SS and RE1-TT as the independent test set | Not inspected in this project, same format as RE1-OB |
| 2026-12-05 | Rotate the held-out repetition | Five times more test windows without test cases leaking into fitting |
| 2026-12-05 | Add RE2-SS and RE2-TT, keep RE2-OB out, do not map `error` | User answers to the open questions |
| 2026-12-05 | Fit on pre-injection windows of all cases | Short cases give too few windows for the trainer otherwise |
| 2026-12-05 | Add PetShop as a second data family | Independent authors, application and cloud deployment, native five-minute windows |
| 2026-12-05 | Read `simple_data.csv` / `simple_metrics.csv` for SS and TT | Same values as the raw columns under the RE1-OB naming; found in the structure dry run |
| 2026-12-05 | Variant B uses contamination 0.10 | Pre-registered rule on RE1-OB only: mean window F1 0.613 / 0.645 / 0.784 / 0.896 for 0.01 / 0.02 / 0.05 / 0.10. Its all-case false-alert rate is 0.106 against 0.068, which is reported next to F1 |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `backend/.ai/backend-conventions.md`, `backend/.ai/testing.md`
- `docs/detection/external-validation.md`
