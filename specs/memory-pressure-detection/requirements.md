---
slug: memory-pressure-detection
title: Detect memory pressure that the Isolation Forest models miss
author: Yasin Serhat Peker
area: ml
status: active
verification: full
created: 2026-12-09 13:35
updated: 2026-12-09 15:30
branches: feature/memory-pressure-detection
---

# Detect memory pressure that the Isolation Forest models miss

## Problem

The models active since 2026-12-09 catch 7 of 8 holdout faults with no false alarms
(otlp-runtime-signals). The one miss is `memory_pressure` on payments-api
(`memory_mb: 32`, 360 s, holdout 2026-12-09 06:30 UTC). It was also missed in the
2026-12-05 baseline, so payments-api stays at recall 0.50.

The signal is present. In the 06:30 window payments-api memory was 115.7 MB. The training
median was 72.8 MB, the training maximum 86.2 MB and the 15-minute rolling mean 83.9 MB
(+38 %). The Isolation Forest still scored the window −0.038 against a threshold of ~0.
`memory_average_mb` has no univariate guard, and `relative_to_15m.memory_average_mb` is
not among the candidate features. A one-dimensional spike is diluted across twelve
features.

## Scope

**In:**

- Make sudden memory growth visible to the detector through a relative memory guard
  gated by the normal memory level.
- Retrain candidates for all five demo services from clean traffic.
- Rerun the eight-fault holdout with order traffic and record per-service F1 and recall.

**Out:**

- Changing the fault catalogue or the size of the `memory_pressure` fault.
- Per-service hand-tuned thresholds.
- Incident correlation, root-service choice and the dashboard.
- New detector types.

**Existing behaviour preserved:**

- Detection of the other seven faults.
- Precision 1.0 on the holdout and the calibration alert rate on clean traffic.
- `features.v2` rows keep scoring with the models trained on them.
- Every decision still records model version, configuration and reasons.

## Acceptance criteria

- [x] A window whose memory rises well above its 15-minute rolling mean is flagged, and
      reports a memory reason, in a deterministic detector test → `auto:test`
- [x] Normal memory drift (slow growth, restart drop, restart refill) in a fixture is
      not flagged →
      `auto:test`
- [x] The backend test suite passes → `auto:test`
- [ ] Retrained candidates' F1 and recall are recorded per service in `tasks.md`, next to
      the 2026-12-09 baseline (recall 7/8, precision 1.0); `memory_pressure` on
      payments-api catches at least 1 of 2 windows → `manual:api`
- [ ] The holdout has no false positives, and the calibration alert rate does not rise
      above the 2026-12-09 models' rate → `manual:api`
- [ ] New models are activated only after the user approves the numbers → `manual:api`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/detection/isolation_forest.py` | Relative memory guard with a level gate; detector version bump |
| `backend/demo/tests/test_isolation_forest.py` | Memory spike and drift fixtures |
| `DetectorModel` rows (local only) | New trained candidates; activation by the user |
| `backend/demo/management/commands/show_model_scores.py` | Precision, pooled totals, `--features` (with training-data alert rates), `--candidate` |
| `backend/demo/management/commands/show_external_scores.py` | New read-only summary of stored external benchmark results |
| `backend/demo/management/commands/_report_text.py` | Turkish and English wording and number formats for the presentation tables |
| `backend/demo/detection/external_results/final-e02884e/` | Stored result JSON files of the final external run (default input of the summary) |

## Open questions

None. Resolved 2026-12-09 on activation (agent's recommended defaults, user approved
activation; the user may revise):

1. Catching only the first fault window is acceptable. The target stays at least 1 of 2
   `memory_pressure` windows on payments-api.
2. Only the relative memory guard is added; no absolute memory limit.
3. The three rows per window are one per feature schema (`features.v1`, `v2`, `v3`).
   Only the `features.v2` row is scored, and it holds the rolling mean. Expected, not a
   defect.
