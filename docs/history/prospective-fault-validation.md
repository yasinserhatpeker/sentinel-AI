# Prospective local fault validation — 26 November 2026

## Frozen protocol (recorded before new faults)

The following active artifacts are frozen for this validation. Version 1.5.0 candidates remain inactive. No model fitting, feature selection or threshold change may use the new fault labels before this run is reported.

| Service | Active artifact | Detector version |
|---|---|---|
| orders-api | `if-206759ef7a36418f9513ad066dca18dc` | 1.3.0 |
| payments-api | `if-548a2032f8b545149340a20a12e9f801` | 1.4.0 |
| inventory-api | `if-4b42e7d0c03b40c3ba6229b47c0a3531` | 1.2.0 |
| notifications-api | `if-205a64d4919c4f01940caeccb1e0117f` | 1.4.0 |
| reporting-worker | `if-67cb57adbfa142dda59c39adfa21831d` | 1.4.0 |

All tests run only in the local demo environment with the varied real-business workload active. Experiments are sequential and each fault lasts 360 seconds, followed by at least 120 seconds of recovery before another fault. Pre-registered scenarios:

1. `payments-api` high latency, `delay_ms=750`, seed 6201.
2. `notifications-api` error burst, `error_probability=0.6`, seed 6202.
3. `inventory-api` database slowdown, `delay_ms=600`, seed 6203.
4. `reporting-worker` queue backlog, `delay_ms=5000`, seed 6204; submit real report jobs throughout the fault so the queue signal can be measured.

For each experiment, compare the frozen active Isolation Forest and existing Static Threshold and Median/MAD decisions on the same non-conflicting, complete five-minute windows. Record actual feature metrics, source-minute coverage, TP/FP/FN/TN and detection delay where available. A fault with no measured injected signal or no complete feature window is **inconclusive**, not a detector success or failure. These experiments must not be used to tune the models; later changes require another fresh holdout. Ground-truth active and recovery windows are excluded from normal training candidates for all services, protecting dependent services from training contamination.

Protocol note (18:59 UTC): The second fault starts soon after the first, so its two generated pre-fault labels overlap the first fault or its recovery. Such overlapping windows are excluded from false-positive calculations. After the final experiment, independently collect complete fault-free windows to estimate false alarms; report sensitivity and false alarms separately until then. This note was added before results for the second fault's final window were read.

## Results

### Run 1 — payments-api high latency (seed 6201)

Experiment `ca9aa041-a1b5-402f-8f66-1b3df7fe5fe0` started at 18:44:23 UTC and stopped at 18:46:34 UTC, **earlier than the registered 360 seconds**. The watchdog reconciled missing runtime state; the reason for the premature clearing is not established. This is a protocol deviation, so its scores are diagnostic only and must not be combined with the final holdout result.

The five-minute 18:30 and 18:35 normal windows had no feature rows after the task restart. Both were materialized once from their existing five source minutes before reading model results. Their payments-api p95 latency was 70.5 and 98.7 ms. In the 18:40 and 18:45 windows, measured p95 latency reached 790.9 and 820.1 ms. All four windows had five source minutes. The frozen Isolation Forest and Static Threshold each returned 2 TP, 0 FN, 0 FP, 2 TN. Median/MAD returned 0 TP, 2 FN, 0 FP, 2 TN. The active fault covered only 37 seconds of the 18:40 window and 94 seconds of the 18:45 window; these are mixed windows and the percentages must not be presented as a full-duration experiment.

### Run 2 — notifications-api error burst (seed 6202)

Experiment `796cab57-0654-4611-8319-049067291eec` started at 18:52:09 UTC. The runtime remained active through its planned expiry at 18:58:09, and the watchdog stopped it at 18:58:34 UTC. Recovery ended at 19:00:34 UTC. The 18:50 and 18:55 windows contained 36 and 61 observed requests with 38.9% and 45.9% error rates; each had five source minutes. The frozen Isolation Forest and Static Threshold each recorded 2 TP and 0 FN; Median/MAD recorded 0 TP and 2 FN. Generated normal labels at 18:40 and 18:45 overlap the previous fault and were excluded from false-alarm estimates. The 18:50 and 18:55 windows mix fault and normal periods, so the two detections are evidence of responsiveness, not a stable recall estimate.

### Run 3 — inventory-api database slowdown (seed 6203)

Experiment `aa6acde0-a9ae-42d9-a3d2-239830ba5726` started at 19:00:58 UTC after the second run's recovery ended. It ran through its registered 19:06:58 expiry and was stopped by the watchdog at 19:07:04 UTC. Recovery ended at 19:09:04 UTC. The 19:00 and 19:05 windows each contained 60 requests and five source minutes. HTTP p95 was 1,253.5 and 1,265.3 ms; database query p95 was 1,223.1 and 1,232.8 ms. Both frozen Isolation Forest and Static Threshold recorded 2 TP and 0 FN, while Median/MAD recorded 0 TP and 2 FN. Its two generated normal windows overlap the second fault and are excluded from false-alarm analysis.

### Run 4 — reporting-worker queue backlog (seed 6204)

Experiment `6edbd99c-cbf2-49b6-8c32-3d35bebc376e` started at 19:09:25 UTC after the third run's recovery ended and ran to its 19:15:25 expiry. Four bursts of 50 real report creation requests all returned HTTP 201. The observed Redis queue reached 54 jobs and the oldest queued job reached 74 seconds in minute telemetry. The complete 19:05 and 19:10 feature windows contained five source minutes each, with maximum queue depths 34 and 30 and oldest-job ages 15.5 and 50.3 seconds. Frozen Isolation Forest recorded 2 TP and 0 FN; Static Threshold and Median/MAD each recorded 0 TP and 2 FN. The 19:05 window contains only 35 seconds of fault and is diagnostic; the 19:10 window is the fully active primary observation. A late watchdog stop initially mislabelled 19:15 as fault-active; this was corrected to recovery using the runtime expiry before the final counts were read.

### Round 1 final frozen-decision review

The first payments run ended early and remains diagnostic. The three complete-duration runs each produced two five-source-minute fault-labelled windows. Across those six windows, the frozen active Isolation Forest detected 6/6, Static Threshold detected 4/6, and Median/MAD detected 0/6. The reporting queue windows account for both additional Isolation Forest detections. These are small, locally injected and partly mixed-time windows, not a general accuracy estimate. Across 11 complete, fault-free windows per service from 19:25 through 20:15 UTC, active models generated two alerts in 55 service-windows (one payments, one reporting). These are operational false-alert candidates, not proven ground-truth normal labels. No model parameter was changed using round 1 results.

## Round 2 — additional fault types and a fixed normal-data candidate

Recorded 27 November 2026 before the next fault. Fit up to but excluding **26 November 2026 21:05 UTC** from local, quality-filtered `features.v2` normal candidates. The fit may use historical normal traffic only; all known fault/recovery windows are excluded across services. Keep the current active artifacts fixed, train inactive candidates with the unchanged version 1.5.0 algorithm, `contamination=0.05`, `random_state=42`, and record fit, calibration and validation day support. Do not activate a candidate based on these faults alone.

The following new faults are fixed before observing their outcomes. Run one at a time, each for 360 seconds plus at least 120 seconds recovery:

1. `orders-api` high latency, `delay_ms=400`, seed 7301.
2. `payments-api` error burst, `error_probability=0.25`, seed 7302.
3. `inventory-api` database slowdown, `delay_ms=350`, seed 7303.

For the primary detection count, require all five source minutes and at least 240 seconds of actual injected fault overlap in the five-minute window. Report shorter labelled windows separately. Clean controls must end before the first fault or start at least five minutes after the final recovery. Compare each inactive candidate to the unchanged active artifact on exactly the same new windows; report misses and false alerts separately. These three scenarios become development evidence if used to adjust the model; any adjusted model then needs another new, untouched holdout round.

Inactive candidates fitted before the new faults:

| Service | Candidate artifact | Fit / calibration / validation rows | Validation alerts |
|---|---|---|---|
| orders-api | `if-30508fb28d954a9490fca10aa1effa73` | 62 / 58 / 64 | 4 / 64 |
| payments-api | `if-901a5377f45b45eda71a923fa8cc22b8` | 62 / 57 / 63 | 3 / 63 |
| inventory-api | `if-9eeea0c54a43489e9fdf8917035700dc` | 62 / 57 / 63 | 2 / 63 |

The disjoint-day split put 26 November observations in validation rather than fitting. These candidates test the unchanged algorithm on a later day; they **do not yet demonstrate that the model learned from more normal examples**. Enough complete normal observations on a further day are required before the extra day can move into fitting without sacrificing independent validation. All three candidates remain inactive.

The 27 November 06:25 UTC pre-fault window has five source minutes for each of the three target services. Both active and inactive models returned normal on all three. Run 7301 started at 06:34:58 UTC as experiment `96ad3f5f-0d82-4bb3-bb69-044a177971ed`, deliberately covering the full 06:35–06:40 window. Its Redis fault TTL was 348 seconds shortly after start. It expired at 06:40:58 and was recorded as stopped at 06:41:24, with recovery through 06:43:24. The primary 06:35 window had 60 requests, HTTP p95 of 462.6 ms and five source minutes. Both frozen active and inactive candidate models detected it (1/1 each). The 06:40 window has only 58 seconds of actual fault and is excluded from the primary count. There is no evidence of candidate improvement from this run.

Run 7302 started at 06:45:06 UTC as experiment `ac2e22d0-3eac-405e-9fc6-3c24c0982f50`. Its configured fault expired at 06:51:06 and the watchdog recorded the stop at 06:51:24, with recovery through 06:53:24. The complete 06:45–06:50 primary window contained 57 real payments requests, a measured 14.0% HTTP error rate, five source minutes and 294 seconds of actual fault overlap. Both the frozen active model and inactive candidate detected it (1/1 each). The measured error rate is lower than the configured 25% per-request injection probability, as expected with a finite number of requests; evaluation uses the measured value. No candidate improvement is established.

Run 7303 started at 06:55:10 UTC as experiment `7df816cc-7160-41c0-ba15-cf754bae7a2d`. Its configured fault expired at 07:01:10 and the watchdog recorded the stop at 07:01:24, with recovery through 07:03:24. The complete 06:55–07:00 primary window contained 87 inventory requests and five source minutes; measured HTTP p95 was 781.6 ms and database-query p95 was 723.0 ms. Actual fault overlap was 289 seconds. Both frozen active and inactive candidate models detected it (1/1 each).

Across the three primary full-source windows, active and candidate models each detected 3/3. This is sensitivity on three locally injected, service-specific windows, not an accuracy estimate or evidence that more training data improved the model. The second payments window (06:50) had only 67 seconds of fault overlap and both models returned normal; it is excluded from the primary count. The orders second window (06:40) had only 58 seconds of overlap and both models returned anomaly; it is also excluded. Clean-window false alerts are assessed separately below.

The pre-fault 06:25–06:30 control window contained five source minutes and 27 requests per target service. Measured HTTP p95 values were 92.5 ms for orders, 106.2 ms for payments and 69.3 ms for inventory. Both active and candidate models returned normal for all three service-windows (0/3 alerts each). The post-recovery control is sampled separately after the last experiment's 07:03:24 recovery end plus a five-minute guard.

The post-recovery 07:10–07:15 control window started more than five minutes after recovery ended, contained five source minutes and 66 requests per target service. Measured HTTP p95 values were 60.8 ms for orders, 68.2 ms for payments and 82.7 ms for inventory, with 0% HTTP errors for all three. Both active and candidate models returned normal for all three service-windows (0/3 alerts each). Across the two clean windows per service, each model produced 0/6 alerts. These windows span only two observed traffic levels and are too few to estimate a dependable false-positive rate.

**Round 2 decision:** No candidate is activated. The three new faults increased prospective scenario coverage and confirmed that the current active models respond to these injected signals; inactive candidates showed no advantage. Isolation Forest fitting used only normal candidates, so adding fault experiments did not make it learn from fault examples. Keep collecting complete, diverse, fault-free windows on a later day; then fit an inactive artifact with more normal examples while preserving a separate later-day normal validation set. Any threshold or feature change informed by these three faults must be checked on new, untouched fault experiments and external labelled data before promotion.
