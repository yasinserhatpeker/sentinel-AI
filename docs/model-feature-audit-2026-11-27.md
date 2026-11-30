# Read-only model feature audit — 27 November 2026

The local command `python manage.py model_feature_audit --start 2026-11-17T00:00:00Z --end 2026-11-27T12:15:00Z` reports each service's five-minute coverage, missing candidate inputs, six-hour traffic periods, active artifact feature names, and a **provisional** feature selection on the current chronological fit split. It only reads aggregate telemetry and model metadata. It does not fit or activate an artifact. For a shorter operational period, pass a shorter `--start` and `--end`; long ranges include intentional idle days in the missing-window count.

| Service | Materialized windows | Eligible normal windows | Current fit rows | Active inputs | Fit preview inputs |
|---|---:|---:|---:|---:|---:|
| orders-api | 313 | 162 | 83 | 12 | 10 |
| payments-api | 313 | 160 | 82 | 11 | 11 |
| inventory-api | 320 | 160 | 82 | 30 | 12 |
| notifications-api | 312 | 160 | 82 | 12 | 12 |
| reporting-worker | 312 | 159 | 81 | 12 | 11 |

Findings:

- The active inventory artifact still uses 30 features from an older model version. The present selector would use 12 on today's fit split, but this is a preview and does not change the active artifact.
- The preview includes time-of-day and available dependency latency features for most services. Inventory's `time.hour_cos` is not considered after the 12-feature cap. Orders has no observed upstream latency delta in any of its 83 fit rows; reporting has no downstream latency delta in any of its 81 fit rows. These are service topology differences, not necessarily collection failures.
- `failed_task_count` and `queue_oldest_age_max_seconds` are absent in most API services' fit rows. They are not automatically zero; the report keeps missing values distinct from zero. Selected feature names and the per-field reason are included in the JSON command output.
- At the 12:15 UTC snapshot, the new workload had two materialized windows from the 12:00–12:15 UTC range per service out of three possible, one with all five source minutes. The latest expected window can lag materialization; this snapshot alone is not a run-wide coverage verdict.

Next: let the bounded workload finish, rerun both `model_data_growth` and `model_feature_audit` on the completed interval, then compare candidate feature sets and independently held-out normal/fault decisions. The preregistered data gate remains in force; this audit does not justify retraining or activation.
