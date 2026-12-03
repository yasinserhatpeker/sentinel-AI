# Prospective candidate holdout, round 2 — frozen before faults

Run only against the local demo stack. The 29 November 06:15–07:03 UTC faults were observed before this plan and must not tune any candidate. Keep active models and these candidates frozen: orders `if-754f3ad70e22401ca5412c5fb6b1c83e`, payments `if-be513f76eae2458292b5e67524b1aa94`, inventory `if-6d9df843fae246178949968b63bf2974`, notifications `if-61e4a837d37a48c0aeec6f46d2dd11bd` (all `features.v2`), reporting `if-5447f3d2351f40258fe49618029d81e4` (`features.v3`). The v3 reporting candidate was trained on data before 29 November and remains inactive. Its 28 November normal validation count was 9 alerts in 130 complete windows, versus 3 for the active v2 model.

Wait until at least eight common five-minute clean windows have completed after the new reporting candidate was created. Verify controls at **17:43 UTC** or later; the feature scheduler has a two-minute completion guard, so the 17:30 window is not expected to appear until about 17:41. Use the bounded real-business workload `fault-holdout2-20261129`; it is not synthetic model input. Each fault lasts 360 seconds, followed by at least 120 seconds of recovery. Start near a five-minute boundary. A primary observation needs all five source minutes, at least 240 seconds of actual fault overlap and a measured metric effect. Mixed windows are diagnostic. Do not use these faults to tune the frozen candidates. No automatic activation.

| Order | Service | Fault | Parameter | Seed |
|---:|---|---|---|---:|
| 1 | reporting-worker | queue backlog | 5000 ms; 50 real report jobs near start and at minute 3 | 8501 |
| 2 | orders-api | high latency | 250 ms | 8502 |
| 3 | payments-api | error burst | probability 0.20 | 8503 |
| 4 | inventory-api | error burst | probability 0.20 | 8504 |
| 5 | notifications-api | database slowdown | 250 ms | 8505 |
| 6 | reporting-worker | high latency | 300 ms | 8506 |
| 7 | orders-api | database slowdown | 250 ms | 8507 |
| 8 | payments-api | database slowdown | 250 ms | 8508 |
| 9 | inventory-api | high latency | 300 ms | 8509 |
| 10 | notifications-api | error burst | probability 0.20 | 8510 |
| 11 | reporting-worker | error burst | probability 0.20 | 8511 |
| 12 | orders-api | high latency | 150 ms | 8512 |
| 13 | payments-api | error burst | probability 0.10 | 8513 |
| 14 | inventory-api | high latency | 150 ms | 8514 |
| 15 | notifications-api | error burst | probability 0.10 | 8515 |
| 16 | reporting-worker | database slowdown | 250 ms | 8516 |

The first queue experiment specifically verifies that retained minute maxima flow into a complete `features.v3` row. If the depth and age do not rise in that row, mark it inconclusive regardless of a model alarm. A primary fault window must show a measured change against the immediately preceding complete five-minute baseline: queue depth > baseline with positive oldest age, latency or DB p95 > baseline by 25 ms, or error rate > baseline by 1 percentage point. An injection without this effect is inconclusive. Compare active v2, candidate v2/v3, Static Threshold and Median/MAD on identical time windows. Separately compare all models on complete, fault-free controls outside recorded fault/recovery plus a 60-minute history guard. Count a service's prospective support only from experiments that started after its particular candidate was created.

## Observations

Pending.
