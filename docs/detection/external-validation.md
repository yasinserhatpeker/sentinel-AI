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
