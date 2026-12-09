---
slug: memory-pressure-detection
title: Detect memory pressure that the Isolation Forest models miss
author: Yasin Serhat Peker
area: ml
status: active
created: 2026-12-09 13:35
updated: 2026-12-09 14:35
---

# Design — Detect memory pressure that the Isolation Forest models miss

## Approach

1. Add a relative univariate guard, `relative_to_15m.memory_average_mb`, to
   `UNIVARIATE_GUARD_MINIMUM_DELTAS`. Its value is
   `(memory − 15-minute rolling mean) / rolling mean`, read through `feature_vector`, so
   the stored feature contract does not change. Its reason is
   `isolation_forest.univariate_guard.relative_to_15m.memory_average_mb`.
2. The guard limit is `median + max(8 · scaled MAD, 0.15)` over clean training rows. The
   observed maximum is not used: restart refills in normal history reach +33–42 %.
3. The guard fires only when memory is also above its normal level, the 95th percentile
   of `memory_average_mb` in training (`level_floor`). A restart refill grows fast but
   stays below that level; an allocation rises past it.
4. The relative memory feature is **not** added to the Isolation Forest inputs. In a
   trial it displaced `time.hour_cos` under the 12-feature cap and doubled payments-api
   calibration alerts (3 → 6) without helping the miss.
5. Bump `ISOLATION_FOREST_VERSION` to 1.6.0 so decisions trace to the new configuration.
6. Retrain candidates on the active models' range (2026-12-05 to 2026-12-09 00:00),
   rerun the eight-fault holdout with order traffic and compare against the active
   models. Activate only on the user's approval.

## Blocking decisions

### Data ownership and retention

- Status: `not_applicable: no new stored data; features already hold the rolling mean`
- Scope, source and retention/deletion behaviour: unchanged.
- Migration required: no

### Authentication and query visibility

- Status: `not_applicable: no endpoint or query scope changes`
- Access mode and scope: unchanged.
- Denial behaviour: unchanged.

### Mutation, audit and logging

- Status: `confirmed`
- State-changing paths: new `DetectorModel` rows from training; activation through the
  existing path, only after user approval.
- Audit and safe logging decision: model version, configuration and guard limits are
  stored on the model as today; no telemetry values are logged.

### Telemetry contract and privacy

- Status: `not_applicable: no schema, cardinality or egress change`
- Schema/version and cardinality controls: `features.v2` unchanged.
- Redaction and external-egress decision: unchanged.

### Operational safety

- Status: `confirmed`
- Retry/idempotency, fault-injection controls and rollback: faults run only in the local
  demo stack. Rollback means reactivating the 2026-12-09 models, which stay `retired`
  and loadable.

## Probe findings

- `backend/demo/detection/isolation_forest.py:54` — `UNIVARIATE_GUARD_MINIMUM_DELTAS`
  has no memory entry.
- `backend/demo/detection/isolation_forest.py:134` — the absolute guard formula is
  `max(observed_max + 10 %, median + 8·scaled MAD)`. For payments-api (median 72.8,
  scaled MAD ≈ 7.1, max 86.2) it gives ≈129 MB, above the 115.7 MB fault window.
- `backend/demo/detection/isolation_forest.py:87` — relative features are computed at
  scoring time from `feature_values["rolling_15m.<field>.mean"]`.
- Training history (2026-12-05 to 2026-12-07) holds one restart at 2026-12-05 06:35 UTC.
  Relative memory there was +0.33 (payments-api) and +0.42 (notifications-api) at an
  absolute level of 70–71 MB, below each service's normal level.
- The API container runs code baked into its image; tests must mount `backend/` to run
  the working tree.
- Active payments-api model `if-ad402c7e…`: its features include `memory_average_mb`
  but not the relative memory feature. Its evaluations: high_latency 2/2 (twice),
  memory_pressure 0/2.
- Fault windows (UTC): 06:25 83.7 MB (+0.2 %), 06:30 115.7 MB (+38 %), 06:35 90.6 MB
  (−4 %). Scores stayed below the threshold. The 06:40 alert came from latency after
  the fault.

## Rejected alternatives

| Option | Why not |
|---|---|
| Lower the payments-api threshold | Hand tuning per service; raises false alarms on every signal |
| Absolute memory guard with the existing formula | Gives ≈129 MB on payments-api and still misses the fault |
| Make the fault larger | Hides the detector weakness instead of fixing it |
| Relative memory as an Isolation Forest input | Displaced `time.hour_cos`; payments-api calibration alerts 3 → 6 |
| Relative guard calibrated on the observed maximum | Restart refills set the payments-api limit to 0.363, just under the fault's 0.38 |

## API and data contract

- Endpoint(s): none.
- Event/schema fields: none; a new model feature name and guard key in `DetectorModel.configuration`.
- Query parameters and response shape: unchanged.
- Compatibility: older models keep their own feature list and guard set.

## Impact analysis

- Changed: Isolation Forest guard set and version; model inputs unchanged.
- Possibly affected: false positives on services whose memory jumps after restarts or GC.
- Risk: medium. Mitigated by calibration alert rate and holdout precision checks before
  activation.
- Recommendation: proceed.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-09 | Use a relative memory signal, not an absolute limit | The absolute limit misses the observed fault |
| 2026-12-09 | Accept 1 of 2 fault windows; no absolute memory guard | The rolling mean absorbs the spike in the second window |
| 2026-12-09 | Guard only, gated by the training p95 memory level; no new model input | Keeps the Isolation Forest unchanged and ignores restart refills |

## Rules consulted

- `CLAUDE.md`
- `specs/README.md`
- `backend/.ai/testing.md`
- `specs/archive/2026-12-09-otlp-runtime-signals/`
