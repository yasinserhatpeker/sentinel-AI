---
slug: external-holdout-validation
title: Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data
author: Yasin Serhat Peker
area: ml
status: active
verification: full
created: 2026-12-05 11:12
updated: 2026-12-05 12:10
branches: feature/external-holdout-validation
---

# Independent external validation of the Isolation Forest method on unseen RCAEval and PetShop data

## Problem

The only external measurement so far uses RCAEval RE1-OB (Online Boutique). That test set
was inspected during development, so its F1 range (0.43–0.94) is exploratory and cannot be
presented as an unbiased result. The current command also scores only repetition 5, which
leaves about ten test windows per service on a 12-minute case. The project report needs one
honest, reproducible estimate on systems that nobody has looked at.

## Scope

**In:**

- Run the existing training method, unchanged, on RCAEval RE1-SS (Sock Shop), RE1-TT
  (Train Ticket), RE2-SS and RE2-TT. Nobody has inspected these subsets in this project.
- Let the benchmark command read these subsets (`--subset RE1-OB | RE1-SS | RE1-TT |
  RE2-SS | RE2-TT`). RE1-SS and RE1-TT cases are read from `simple_data.csv`, RE2 cases
  from `simple_metrics.csv`, RE1-OB from `data.csv`.
- Take a service's normal training windows from the pre-injection part of every case in the
  subset, not only from the cases where that service is the root. Short RE1-SS and RE1-TT
  cases otherwise give fewer than the 40 fitting and 10 calibration windows the trainer
  requires.
- Rotate the held-out repetition (leave one repetition out) so every case is tested exactly
  once. Folds split by repetition number across all services, so no case of the test
  repetition is used for fitting or calibration.
- Report root-service F1 (fault windows of the service's own cases and their pre-injection
  windows) and, separately, the false-alert rate over the pre-injection windows of every
  test case.
- Add the Amazon PetShop dataset (CLeaR 2024, CC BY 4.0) as a second, independent data
  family: a different research group, application and cloud deployment. Its metrics are
  already in five-minute windows. Only requests, latency and availability exist, so it
  tests the method without CPU and memory.
- Freeze and commit the protocol before the first test run. Run the final test once.
- Record results, window counts, field coverage and limits in
  `docs/detection/external-validation.md`.

**Out:**

- Changing the model, features, thresholds or guards because of a test result.
- Any write to the database, model artifacts, telemetry or incidents. The command stays
  read-only.
- Committing any dataset file or derived data to the repository.
- RE3 (code-level faults with a different fault taxonomy).
- RE2-OB and RE1-OB as independent data. Both come from Online Boutique, the system used
  during development.
- Mapping the per-service `error` column to `error_rate`. That would change the method under
  test and require RE1-OB to be re-measured. It can be a separate experiment later.
- Logs and traces in RE2 archives. Only metric files are read.
- Activating or comparing local service models.

**Existing behaviour preserved:** `benchmark_rcaeval <archive> --service <name>` without
new options still reads RE1-OB and returns the same report as today.

## Acceptance criteria

- [ ] `--subset` selects the archive prefix, metric file name and service list. Without it,
  the command behaves as before → `auto:test`
- [ ] Normal training windows come from the pre-injection part of all cases of the training
  repetitions, and post-injection windows of non-root services are never used → `auto:test`
- [ ] With rotation, each case is tested exactly once, and no fold uses a test case for
  fitting or calibration → `auto:test`
- [ ] Tests use a small synthetic archive built in the test. No real dataset file is
  stored in the repository → `auto:test`
- [ ] The downloaded archives match the MD5 sums published on the Zenodo record →
  `auto:check`
- [ ] The protocol (code commit, feature list, split, thresholds, metrics) is committed
  before the first RE1-SS or RE1-TT test run → `manual:review`
- [ ] A `benchmark_petshop` command (or `--source petshop`) fits on the no-issue period,
  scores the issue periods and is covered by synthetic-file tests → `auto:test`
- [ ] PetShop results are recorded per root-cause node and traffic scenario, with the
  mapped fields and the labelling rule for issue windows → `manual:run`
- [ ] RE1-SS, RE1-TT, RE2-SS and RE2-TT results are recorded per service with TP/FP/FN/TN, precision,
  recall, F1, window counts and mapped fields, from a single final run → `manual:run`
- [ ] The all-case pre-injection false-alert rate is reported separately from the
  root-service F1 → `manual:run`
- [ ] `docs/detection/external-validation.md` presents RE1-OB as exploratory and the new
  subsets as independent, with their limits → `manual:review`
- [ ] Backend suite passes → `auto:test`

## Affected areas

| Area | Planned change |
|---|---|
| `backend/demo/detection/rcaeval_benchmark.py` | Subset parameter, metric file name, service lists, all-case normal windows, rotation |
| `backend/demo/management/commands/benchmark_rcaeval.py` | `--subset`, `--rotate` options and JSON report |
| `backend/demo/tests/` | Synthetic-archive tests for subset selection and fold separation |
| `backend/demo/detection/petshop_benchmark.py` (new) | Read PetShop metrics, map fields, fit on no-issue data, score issues |
| `backend/demo/management/commands/benchmark_petshop.py` (new) | Read-only command and JSON report |
| `docs/detection/external-validation.md` | Protocol, results and limits |

## Open questions

None. Resolved 2026-12-05 by the user: RE2-SS and RE2-TT are added (1), the `error` column
is not mapped (2), RE2-OB is not independent data (3), PetShop is added as a second data
family (4).
