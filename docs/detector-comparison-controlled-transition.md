# Controlled detector transition report

Run from `backend/` with a clean normal-data interval that ends before the prospective experiment interval:

```sh
python manage.py compare_controlled_model_transition \
  --training-start 2026-11-17T00:00:00Z \
  --training-end 2026-11-28T00:00:00Z \
  --start 2026-11-28T00:00:00Z \
  --end 2026-11-29T00:00:00Z \
  --service orders-api
```

The JSON array has one report per service. It compares persisted active Isolation Forest, Static Threshold and Median/MAD decisions on the intersection of complete, labelled five-minute windows. It reports true/false positives and negatives, missed fault windows and experiments, precision, recall, F1, normal-window false-alert rate, and median detection delay. Support counts show eligible experiments, complete source windows, common decision windows and missing decisions by method. `null` rates or delays mean their denominator is absent. Delay measures from the first labelled fault window, not injection time. A service without an active model is marked `blocked_no_active_model`.

The preregistered `absolute`, `absolute_relative_dependency` and `current` feature variants are fitted only if `model_data_growth` opens its day-split, 60-minute-purged clean-data gate. Feature selection uses fit rows; threshold calibration uses later calibration rows. The independent normal validation day is scored after fitting, and fault labels are scored only on later experiments. Neither segment selects a variant or changes a threshold. The command writes no model, artifact, decision or evaluation and never activates a model. If the gate is closed, all three variants say `blocked` with the gate reasons and no variant scores; active and rule evidence remains visible. A failed variant fit is blocked individually.

Comparison labels are bounded to `--start`/`--end`, and the command rejects training intervals overlapping that range. Existing active-model activation time must precede each included experiment. Every scored variant uses the same complete windows as the active and rule methods. If a required persisted decision is absent, that window is omitted for every method and counted in `missing_decisions_by_method`. Experiments without common fault windows cannot support detection or missed-experiment conclusions.

This is transition evidence, not an activation decision. Keep the preregistered choice and fault parameters frozen before running future faults; do not choose a variant from this report's validation or fault outcomes and then call those same outcomes independent confirmation. Current local data and test execution must be checked before quoting numerical results.
