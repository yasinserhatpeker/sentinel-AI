# Inactive candidate fault holdout — 29 November 2026

## Frozen protocol, before observing new faults

This is a local demo-only prospective check. Keep every active and candidate model fixed. Use the already running varied real-business workload (`fault-holdout-20261129`, 30-second cycles) and wait for at least two complete five-minute clean source windows before the first fault. Run faults sequentially for 360 seconds each and leave at least 120 seconds for recovery. A primary fault window needs all five source minutes, at least 240 seconds of actual injected overlap, and a measured effect in the relevant telemetry. Mixed windows are diagnostic only. Do not tune features or thresholds from these results. Do not activate a candidate automatically.

| Service | Active artifact | Frozen candidate | New fault | Parameter | Seed |
|---|---|---|---|---|---:|
| orders-api | `if-206759ef7a36418f9513ad066dca18dc` | `if-754f3ad70e22401ca5412c5fb6b1c83e` | error burst | probability 0.15 | 8401 |
| notifications-api | `if-205a64d4919c4f01940caeccb1e0117f` | `if-61e4a837d37a48c0aeec6f46d2dd11bd` | high latency | 300 ms | 8402 |
| inventory-api | `if-4b42e7d0c03b40c3ba6229b47c0a3531` | `if-6d9df843fae246178949968b63bf2974` | database slowdown | 250 ms | 8403 |
| payments-api | `if-548a2032f8b545149340a20a12e9f801` | `if-be513f76eae2458292b5e67524b1aa94` | high latency | 350 ms | 8404 |
| reporting-worker | `if-67cb57adbfa142dda59c39adfa21831d` | `if-2c047e20d56d4b80bb92811da719a5ea` | queue backlog | 2000 ms, 30 real report jobs near start and at minute 3 | 8405 |

These five scenarios provide one new fault per service. They do **not** satisfy the promotion gate requiring at least four new completed experiments and three fault kinds per service. Compare candidate, active, Static Threshold and Median/MAD on identical complete windows, report misses and false alerts, and leave candidates inactive unless later independent evidence passes the gate. Normal-control windows from a period affected by any prior fault or its rolling history must be excluded.

## Observations (07:04 UTC)

The two clean five-minute windows ending at 06:05 and 06:10 UTC were present for every service before injection; the 06:10–06:15 UTC window also completed before the first fault. All three had five source minutes per service. Five faults were started at approximately 06:15, 06:25, 06:35, 06:45 and 06:55 UTC. Each ran for its registered 360 seconds, and the next began after the prior recovery. Experiment IDs and exact timestamps are in `candidate-fault-holdout-2026-11-29.jsonl`.

| Service / fault | Primary complete five-minute signal | Active IF | Candidate IF | Static | Median/MAD |
|---|---|---|---|---|---|
| orders-api / 15% error burst | 30 requests; measured error rate 13.3% | detected | detected | detected | detected |
| notifications-api / 300 ms latency | 60 requests; HTTP p95 343.7 ms | detected | detected | missed | detected |
| inventory-api / 250 ms database slowdown | 60 requests; DB p95 537.0 ms; HTTP p95 619.3 ms | detected | detected | detected | detected |
| payments-api / 350 ms latency | 90 requests; HTTP p95 398.0 ms | detected | detected | missed | detected |
| reporting-worker / 2000 ms queue slowdown | 150 requests and 60 additional real report jobs; minute queue depth reached 10, but five-minute feature depth and oldest age were both 0 | alarmed; **inconclusive for queue detection** | alarmed; **inconclusive** | no alarm | alarmed; **inconclusive** |

Each primary window had five source minutes and roughly 295 seconds of actual fault overlap. The comparison command additionally labels a second, short-overlap window as fault-active in several experiments. That mixed window must not be included in the primary sensitivity claim. In particular, notifications candidate detected the mixed second window while active did not; payments active detected its mixed second window while candidate did not. Neither difference establishes a primary-window advantage.

Across the **four valid primary fault windows**, the active and candidate Isolation Forest models each detected 4/4. This is a small local injected set, not a general recall estimate. Static Threshold detected 2/4 and Median/MAD 4/4 on these same windows. For the three clean pre-fault windows per service, candidate/active alert counts were: orders 0/0, notifications 1/0, inventory 0/1, payments 0/0, reporting 1/1. Fifteen clean service-windows are too few for a dependable false-alarm rate. The earlier independent 28 November normal day also showed no consistent candidate false-alarm improvement.

### Queue feature discrepancy

Minute aggregates recorded `queue.depth` maximum 10 at both 06:55 and 06:58 UTC, with oldest queued-job age reaching about six seconds. Yet the `features.v2` row for 06:55–07:00 UTC contains `queue_depth_max=0` and `queue_oldest_age_max_seconds=0`. `_base_feature_defaults` currently takes each minute aggregate's `last_value` for fields named `*_max`; a queue burst that drains before the minute ends is erased. Thus an Isolation Forest alarm in this window cannot be credited to learned queue behavior. Fixing this feature definition changes model inputs and requires a new versioned feature contract, candidate retraining and a new untouched queue fault before using that evidence for promotion.

### Decision

All five candidates remain inactive. The read-only promotion review still reports fewer than four prospective experiments and three fault kinds per service, fewer than eight clean comparison windows, and no independent experiment-level improvement. The reporting queue experiment is inconclusive for the queue signal because of the feature discrepancy. No model was tuned, promoted or replaced using these results.
