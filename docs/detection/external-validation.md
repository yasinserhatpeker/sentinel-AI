# External Isolation Forest validation

## What is measured

SentinelAI trains a separate Isolation Forest for each service on five-minute normal-candidate windows: labelled fault and recovery windows are excluded, but unlabelled faults may remain. Version 1.4.0 accepts windows with at least three observed source minutes and, when HTTP error rate is available, a valid rate below 10%. This avoids treating incomplete or sustained-failure periods as healthy. The model keeps at most twelve observed, varying, nonredundant features. For at least 100 clean windows, the latest 20% is reserved for a separate normal-only validation; the earlier windows are split chronologically between fitting and score calibration. Guard limits use fitting rows only. The calibration alert rate is a threshold diagnostic; the later validation alert rate is an independent normal-only check, **not** fault accuracy. A new artifact stays inactive until explicitly activated. Existing versioned artifacts use their stored features and remain scoreable.

The error-rate guard uses a robust normal percentile so a few unlabelled high-error windows do not make errors appear routine. Values outside the valid 0–1 fraction are ignored when calibrating that guard. Other single-metric guards remain conservative. This does not replace labelled fault review; a backlog with no measured queue increase cannot be detected from queue telemetry.

Local controlled fault evaluations measure a deployed model against local labelled windows. A public dataset probes whether the same *training method* transfers to another system. It does not prove that a local service artifact transfers unchanged to another service or data source. External measurements must be mapped to the same units, timing and semantic meaning before such a claim is possible.

## Public data candidates

| Dataset | Useful parts | Limitation |
|---|---|---|
| [RCAEval RE1-OB](https://zenodo.org/records/14590730) | 125 Online Boutique metric-only fault cases; root service, fault type and injection timestamp | Published for root-cause analysis. Some metrics are proxies for SentinelAI fields; only the injected root service is evaluated. |
| [AIOpsArena](https://github.com/AIOpsArena/dataset) | Service and container metrics plus fault-injection truth, logs and traces | One-minute long-form metrics need aggregation and service mapping. |
| [Synthetic Time Series for Anomaly Detection in Cloud Microservices](https://github.com/Mohamed164/AD-microservice-app) | Labelled multivariate metrics and FIS actions | Synthetic; roughly 470 columns and workload-specific naming require careful feature mapping. |

RE1-OB is the first reproducible benchmark because its 31 MB metric archive has 25 cases per injected root service. The offline command reads the archive directly and writes no telemetry, training or incident table. For each service, normal five-minute windows from repetitions 1–3 fit the model, normal windows from repetition 4 calibrate it, and both normal and fault windows from repetition 5 are the test set. The injection timestamp defines the label boundary; incomplete windows are discarded. Test labels never set the threshold.

Download `RE1-OB.zip` from the [Zenodo record](https://zenodo.org/records/14590730) outside the repository and run:

```sh
cd backend
python manage.py benchmark_rcaeval /path/to/RE1-OB.zip --service adservice
```

Repeat with `cartservice`, `checkoutservice`, `currencyservice`, and `productcatalogservice`. Reports include mapped/selected features, split counts, TP/FP/FN/TN, precision, recall and F1. The adapter uses five-minute medians. It **assumes** the RE1 latency columns are in seconds and converts them to milliseconds; this assumption needs confirmation against source instrumentation before cross-system use. Memory is converted from bytes to MB. RE1 p90/mean latency serves as a proxy for SentinelAI request p95; `workload`/`load` serves as a proxy for request count. Queue, database and error-rate measurements are unavailable for some cases. These semantic gaps limit conclusions about the deployed SentinelAI detector.

On 26 November 2026, the five-service RE1-OB exploratory run produced:

| Root service | TP | FP | FN | TN | F1 |
|---|---:|---:|---:|---:|---:|
| adservice | 17 | 2 | 0 | 15 | 0.944 |
| cartservice | 9 | 2 | 8 | 15 | 0.643 |
| checkoutservice | 5 | 1 | 12 | 16 | 0.435 |
| currencyservice | 16 | 1 | 1 | 16 | 0.941 |
| productcatalogservice | 16 | 7 | 1 | 10 | 0.800 |

These results are exploratory and show that performance varies considerably by service and fault. They are not a guarantee for future outside data. Because the same test set was inspected during development, a later independent benchmark is required before claiming an unbiased final score. In particular, checkoutservice recall and productcatalogservice false alerts remain areas for improvement.

## Independent validation on unseen data (5 December 2026)

Spec: `external-holdout-validation`. The training method was run unchanged on data nobody had inspected in this project: RCAEval RE1-SS and RE2-SS (Sock Shop), RE1-TT and RE2-TT (Train Ticket), and the Amazon [PetShop dataset](https://github.com/amazon-science/petshop-root-cause-analysis) (Hardt et al., CLeaR 2024, CC BY 4.0, commit `2e96f93`). The RCAEval archives match the MD5 sums of the Zenodo record.

**Protocol (committed as `e02884e` before the first run, run once):**

- Five-minute windows aligned to the injection time; windows before injection are normal, later ones are faults. RCAEval SS/TT cases are read from `simple_data.csv` / `simple_metrics.csv`, which hold the same values as the raw Prometheus/Istio columns under the RE1-OB naming.
- RCAEval: a service's normal training windows are the pre-injection windows of every case of the training repetitions. Leave one repetition out: every case is tested once and no test case is used for fitting or calibration.
- PetShop: one model per root node and traffic scenario, fitted and calibrated on the no-issue period (chronological 80 / 20). Every issue of the node is tested. Fields: requests, latency p95 and 1 − availability only.
- Variant A is the current method (contamination 0.05). Variant B uses contamination 0.10, chosen beforehand on RE1-OB only by a written rule (highest mean F1).
- A robust z-score baseline (per-field median and MAD on the same normal windows, threshold calibrated the same way) is reported next to the model. F1 intervals are 95% bootstrap intervals over test cases.

**Pooled results:**

| Data | Variant | Precision | Recall | F1 | Detected cases | Pre-injection false-alert rate | Baseline F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| RCAEval, 4 subsets, 20 services | A (0.05) | 0.878 | 0.887 | **0.883** | 388 / 430 (90%) | 0.082 | 0.921 |
| RCAEval, 4 subsets, 20 services | B (0.10) | 0.833 | 0.935 | 0.881 | 406 / 430 (94%) | 0.131 | 0.908 |
| PetShop, 4 scenarios, 68 issues | A (0.05) | 0.961 | 0.640 | **0.768** | 60 / 68 (88%) | – | 0.665 |
| PetShop, 4 scenarios, 68 issues | B (0.10) | 0.954 | 0.688 | 0.799 | 60 / 68 (88%) | – | 0.703 |

**Per subset (variant A):**

| Subset | Precision | Recall | F1 | Detected cases | False-alert rate | Baseline F1 |
|---|---:|---:|---:|---:|---:|---:|
| RE1-SS | 0.922 | 0.944 | 0.933 | 118 / 125 | 0.050 | 0.952 |
| RE1-TT | 0.876 | 0.853 | 0.864 | 108 / 125 | 0.063 | 0.932 |
| RE2-SS | 0.793 | 0.828 | 0.810 | 76 / 90 | 0.156 | 0.869 |
| RE2-TT | 0.940 | 0.950 | 0.945 | 86 / 90 | 0.056 | 0.937 |
| PetShop high_traffic | 0.961 | 0.702 | 0.811 | 23 / 26 | – | 0.701 |
| PetShop low_traffic | 0.952 | 0.567 | 0.711 | 21 / 26 | – | 0.628 |
| PetShop temporal_traffic1 | 0.952 | 0.625 | 0.755 | 8 / 8 | – | 0.625 |
| PetShop temporal_traffic2 | 1.000 | 0.688 | 0.815 | 8 / 8 | – | 0.694 |

**RCAEval by fault type (variant A, window recall and detected cases):** cpu 0.874 (72 / 80), delay 0.859 (71 / 80), disk 0.900 (74 / 80), loss 0.830 (66 / 80), mem 0.955 (77 / 80), socket 0.933 (28 / 30).

**Findings:**

- On 430 unseen RCAEval cases the method detects 90% of the cases with window F1 0.883. Where a case is detected, the median detection delay is 0 minutes: the first fault window already alarms.
- On RCAEval the simple robust z-score baseline is better in three of four subsets (pooled F1 0.921 against 0.883). On PetShop, which has no CPU or memory fields, the model is clearly better (0.768 against 0.665).
- Variant B raises recall but also the false-alert rate (0.131 against 0.082); pooled F1 is about the same on RCAEval and slightly higher on PetShop. The current setting stays the default.
- Weak spots: RE2-SS `user` (F1 0.667) and `payment`, RE1-SS `payment` (0.809) and PetShop `petlistadoptions` (0 / 4 issues detected in low traffic). RE2-SS also shows a high pre-injection false-alert rate (0.156), and its calibration alert rate reaches 0.19 for `carts` and `orders`, so repetitions differ in their normal behaviour.

**Limits:** RCAEval cases are short (one or two windows on each side of the injection), so per-service intervals are wide. PetShop issue files hold one normal and four fault windows, so its precision rests on very few normal windows. RCAEval latency is p90 and workload a request rate, used as proxies. Only the injected root service is scored. These figures measure the training method, not a deployed SentinelAI artifact.

Reproduce (archives and the PetShop repository outside the repository):

```sh
cd backend
python manage.py benchmark_rcaeval /path/to/RE1-SS.zip --subset RE1-SS --service carts --rotate
python manage.py benchmark_rcaeval /path/to/RE1-SS.zip --subset RE1-SS --service carts --rotate --contamination 0.10
python manage.py benchmark_petshop /path/to/petshop/dataset --scenario low_traffic --node "petInfo_AWS::DynamoDB::Table"
```

`--structure-only` counts cases, windows and mapped fields without fitting or scoring.

## Local controlled-fault review and activation

On 26 November 2026, candidate version 1.3.0 models were compared with the then-active artifacts on local labelled windows. Several experiments assigned conflicting normal/fault labels to the same five-minute window. The comparison below excludes those ambiguous windows and uses each remaining service/window only once. It is a retrospective check, **not** an independent held-out estimate: normal windows may also have participated in model fitting.

| Service | Earlier artifact TP/FP/FN/TN | Version 1.3.0 TP/FP/FN/TN | Outcome |
|---|---|---|---|
| notifications-api | 0/0/4/2 | 4/0/0/2 | Activated |
| orders-api | 0/0/3/2 | 2/0/1/2 | Activated |
| payments-api | 0/0/6/3 | 2/0/4/3 | Activated |

The new models use 235, 241 and 233 normal-candidate training windows respectively, with 12 selected features each. Their chronological normal calibration alert rates were about 2.1%, 0% and 2.1%. The active inventory-api model remains at version 1.2.0 because this review did not show improvement on its latest latency fault. The reporting-worker model remains unchanged because the labelled queue-backlog windows showed zero queue depth and age, leaving no queue signal for a detector to use. New decisions use the activated artifacts; old decisions and evaluations retain their original model version.

## Local data collection and version 1.4.0 review

On 26 November 2026, a bounded eight-hour real demo workload was started at one cycle every 30 seconds. It calls the HTTP and queue paths; telemetry is captured and transformed through the existing collector. No feature rows or timestamps were fabricated. The first 12 cycles succeeded (132 operations, zero failures). Real events from its first minutes were aggregated idempotently after the API and scheduler restart. By 18:15 UTC, each of the five services had two new five-minute feature windows. The run continues in the background until its eight-hour limit; subsequent windows are not included in the candidate models below.

The initial clean candidate counts were 194 for orders-api, 186 for payments-api, 180 for inventory-api, 190 for notifications-api, and 189 for reporting-worker. This is lower than the unfiltered counts because sparse and high-error windows are excluded. New candidate models reserved 20% of these clean windows for normal-only validation; their validation alert rates were 0%, 2.6%, 5.6%, 0%, and 0% respectively. These rates are based on only 36–39 windows per service.

The retrospective comparison used each unambiguous labelled service/window once. It is exploratory: historical normal windows may overlap training, and the same fault set has been inspected during development. The numbers below are TP/FP/FN/TN.

| Service | Previous active | Version 1.4.0 candidate | Outcome |
|---|---|---|---|
| orders-api | 2/0/0/2 | 2/1/0/1 | Keep previous active model |
| payments-api | 2/0/2/3 | 3/0/1/3 | Activate 1.4.0 |
| inventory-api | 7/0/2/12 | 7/0/2/12 | Keep previous active model |
| notifications-api | 3/0/0/2 | 3/0/0/2 | Activate 1.4.0 after zero validation alerts |
| reporting-worker | 0/1/3/1 | 1/0/2/2 | Activate 1.4.0; fault detection remains weak |

The reporting-worker's two missed fault windows have recorded queue depth and queue age of zero. A queue-backlog model cannot reliably detect a backlog when those measurements show no backlog; the fault experiment and telemetry timing need separate investigation. Do not interpret the local comparison as a general accuracy guarantee. More real observations and independent future fault experiments are required before claiming one.

A further ten already recorded five-minute intervals per service were recovered from existing real minute aggregates without changing any previously materialized feature rows. Eligible counts then rose to 206, 198, 191, 202, and 201 in the service order above. Retraining once more with these rows did not improve the unambiguous fault comparison for any service; the active models were therefore left unchanged. The workload continues to add complete windows at real time intervals. Its first partial startup window produced some alerts, while the first complete five-minute window produced none across the five services; these unlabelled observations are monitoring evidence, not a precision estimate.

## Day-separated validation and varied workload

Version 1.5.0 can separate fitting, threshold calibration and normal validation by complete UTC days. It excludes the 60 minutes before each boundary, matching the longest rolling feature history. If there are too few days or too few older rows, it falls back to the previous window split and records `window_fallback` in the artifact. The new metadata includes the split strategy, fit/calibration/validation day counts, embargoed window count and validation support. This addresses adjacent-window leakage; it does not make the observations independent if the same workload pattern repeats across days.

The first day-separated candidates used 73–79 fitting rows, 60–73 calibration rows and 45–46 validation rows. Their normal validation alert rates were 6.5% (orders), 4.4% (payments), 8.9% (inventory), 4.4% (notifications) and 2.2% (reporting). Existing unambiguous fault-window results were unchanged except inventory, which added one false alert. None of these candidates was activated. The check is retrospective and cannot establish future fault recall.

To increase normal workload diversity, a fresh bounded eight-hour run, `model-diverse-20261126`, now rotates 20-minute periods of one, two and three real business transactions per 30-second cycle. The previous steady run's observations remain in the database. The new profile started with 11 successful operations and no failures. It produces telemetry through ordinary HTTP and queue instrumentation; it does not inject or copy feature values. New complete five-minute windows will accumulate in real time. Reassess candidate models only after several distinct traffic periods have been collected, using fresh future fault experiments kept out of training and threshold selection.

## Bringing another dataset

Provide a sample containing UTC time, service, clearly defined metric units and labelled fault intervals. Map source fields to SentinelAI's `features.v2` contract, including missing fields, before scoring an existing artifact. Preserve full normal/fault windows and separate training, calibration and final test by time or by run. Do not tune parameters on the final test set, and report field coverage and all four confusion counts. The current RE1-OB adapter is a pipeline benchmark; it does not import or activate an external model.
