# Feature variant preview — 27 November 2026

The read-only `compare_model_feature_variants` command uses the same eligible normal rows and UTC-day, 60-minute-purged splitter as `model_data_growth`. It examines selected input names and observed input coverage using **fit rows only**. When the clean-data gate opens, it may fit the three preregistered variants in memory and count alerts on the later calibration rows. It does not persist or activate a detector. The validation day and future fault experiments do not enter input selection or threshold fitting.

Run: `python manage.py compare_model_feature_variants --start 2026-11-17T00:00:00Z`.

| Service | Fit rows | Calibration rows | Absolute inputs selected | Absolute + relative + dependency | Current selector | Gate |
|---|---:|---:|---:|---:|---:|---|
| orders-api | 83 | 52 | 5 | 8 | 10 | Closed |
| payments-api | 82 | 51 | 5 | 9 | 11 | Closed |
| inventory-api | 82 | 51 | 6 | 11 | 12 | Closed |
| notifications-api | 82 | 51 | 6 | 10 | 12 | Closed |
| reporting-worker | 81 | 51 | 6 | 9 | 11 | Closed |

All services are below the preregistered 100 fit rows and 90 complete-source fit rows. The command therefore reported null calibration alerts and thresholds and fitted **no** variant. The per-input observed counts and selected names are available in the command's JSON output. The absolute variant retains the five common varying base inputs (`request_count`, `latency_p95_ms`, `cpu_average`, `memory_average_mb`, `db_query_p95_ms`); queue signals vary by service. The relative/dependency variant adds available 15-minute changes and related-service latency; the current selector also includes time-of-day when selected before its 12-input cap. No variant is chosen from these previews.

At the same check, the inventory-api window audit from 12:00 UTC showed 62 expected five-minute windows, 61 materialized and 60 with all five source minutes. Its observed request counts ranged from 18 to 90 per window (median 60). The missing/partial windows are recorded; they are not counted as complete-source support.
