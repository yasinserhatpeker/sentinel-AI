# Bounded normal-data collection — 27 November 2026

## Purpose and frozen gate

Isolation Forest is fitted on healthy service telemetry. The previous three new local faults are validation evidence, not normal training rows. The currently inactive candidates for orders, payments and inventory each fitted only 62 older normal rows and gave the same results as the active artifacts on three complete fault windows and six clean service-windows. They remain inactive.

Before starting a later candidate, use `python manage.py model_data_growth --start 2026-11-17T00:00:00Z` to inspect the *actual* chronological splitter. Require at least 100 fit rows spanning two UTC dates, 20 later calibration rows and 40 still-later validation rows. At least 90/20/40 rows in those respective groups must have all five source minutes. Fault and recovery windows are excluded for all services. The command reports its current reasons and performs no training or activation. These thresholds were recorded before this collection run.

At 07:39 UTC, orders had 199 eligible rows and payments/inventory each had 197. The splitter put only 62 rows from 17 November into fitting for each of the three services; the 18 November rows were calibration and 19, 26, 27 November rows were validation. There were only six eligible rows on 27 November. Fitting another artifact at this point would not increase the fit sample count.

## Real workload collection

The previous long-running local workload was stopped and replaced at 07:38:56 UTC with `growth-20261127-0740`: a 2,700-second run, 30-second cycle interval and `varied` traffic profile. At 07:49 UTC the operator requested a four-hour run, so the short run was stopped after about ten minutes and replaced at 07:49:11 UTC with `growth-20261127-0749`, duration 14,400 seconds. The second run should finish around 11:49 UTC if the host remains awake. The macOS idle-sleep assertion was extended to the same four-hour span. The two run IDs prevent duplicate business record identities.

The profile performs one, two and three genuine business workflows per cycle in successive 20-minute periods. HTTP/ORM/queue instrumentation produces the observations; no fabricated metrics, timestamps or features are inserted. Fault injection is not used during these collection runs. The Mac reported 71% battery and "discharging" despite an AC Power source at 07:48 UTC; uninterrupted collection depends on reliable external power and an open lid.

Early check: the 07:40–07:45 UTC window contained five source minutes, 30 real requests and 0% HTTP errors for each of the five demo services. All five frozen active Isolation Forest models returned normal. This confirms the collection path produces complete feature rows; it is not an end-of-run result.

## Correction found during the run

At 11:25 UTC, the previous normal-data filter appeared to permit a larger fit set: 129 orders rows and 128 payments/inventory rows from 17–18 November. Three inactive version 1.5.0 candidates were fitted at the fixed 11:25 UTC cutoff. On 51 nominal normal validation windows each, they alerted 6, 10 and 3 times respectively, versus 2, 5 and 2 for the frozen active artifacts on the same windows. This did not support activation.

Review then found that `features.v2` carries up to 60 minutes of rolling history. Some apparently normal rows immediately after a controlled fault still contained fault context. The normal-training query and normal-control evaluation now exclude fault/recovery labels plus the following 60 minutes across all services. The three just-fitted artifacts were marked `retired`; active model IDs did not change. The corrected training and evaluation regression tests passed (103 backend tests overall).

At the same 11:25 UTC cutoff, the corrected gate is **closed**. Orders has 155 eligible rows by date: 62 on 17 November, 21 on 18 November, 43 on 19 November, 9 on 26 November and 20 on 27 November. Payments and inventory have 153 each. The chronological split now fits only 53 rows from 17 November, calibrates on 20–21 rows from 18 November (13 complete-source rows), and reserves later dates for validation. It lacks two fit days, 100 fit rows and 20 complete calibration rows. A candidate trained now would not meet the pre-registered quality gate.

The local power log records clamshell sleep from 11:23 to 13:00 Turkey time and another short clamshell interval around 13:02–13:18. The idle-sleep assertion remained active, but it cannot prevent sleep caused by a closed lid. Only sparse raw telemetry exists during that gap. Those missing five-minute windows must not be synthesized or counted as normal samples.

Final run status (27 November, 11:49 UTC / 14:49 Turkey time): the workload runner was stopped at the four-hour wall-clock boundary. Its last log reported 5,654 successful HTTP requests and zero failures. The API is healthy and the worker and scheduler are running. Because the Mac slept with the lid closed, this is not four hours of continuous telemetry.

At the fixed 11:45 UTC cutoff, after the 60-minute fault/recovery exclusion, orders has 159 eligible rows (62/21/43/9/24 on 17/18/19/26/27 November). The chronological split is 83 fit rows (72 complete-source), 43 calibration rows (34 complete-source), and 33 validation rows (30 complete-source). Payments and inventory each have 157 eligible rows and an 82/42/33 split (72/32/30 complete-source). Notifications and reporting are similar: 157 and 156 eligible rows respectively. Every service still fails the preregistered 100 fit, 40 validation, 90 complete fit, and 40 complete validation requirements. No corrected candidate was trained or activated; the three provisional candidates remain retired and the active artifacts remain unchanged. More uninterrupted healthy measurements on later UTC days are needed before fitting and then evaluating a new candidate against untouched fault experiments.

As a supplementary operational check, the frozen active artifacts recorded three anomaly alerts across 100 complete-source service-windows between 08:05 and 11:45 UTC (orders 1/20, payments 2/20, other three services 0/20). This is an alert count, not a validated false-positive rate: ground truth and post-fault rolling context must be checked before classifying any alert as false.

## Follow-up collection started 27 November

At approximately 12:02 UTC / 15:02 Turkey time, started a bounded 12-hour `varied` workload run (`growth-20261127-1204`, 30-second cycle interval). The first four cycles produced 22 successful requests and zero failures. The host was on AC power at 100% battery, and a new 12-hour `caffeinate -is` assertion was verified for idle and system sleep. A closed lid can still interrupt collection. Initial orders gate: 160 eligible rows; fit 83 (72 complete-source), calibration 43, validation 34 (31 complete-source); not ready. This run can grow the current day's validation data, but a later UTC day with enough complete windows is needed before the day-separated fit/calibration/validation split can use older days for fitting. Recheck the gate after the run; keep model versions frozen until it passes, then use the pre-registered untouched faults below.

For the independent full-source windows from 08:05 through 11:25 UTC, after the 60-minute fault-history guard, frozen active models produced 3 alerts in 80 service-windows (orders 1, payments 2, others 0). These are operational false-alert candidates, not a precise false-positive rate. Additional later-day continuous normal data is required before another candidate can be trained safely.

After completion, report complete five-minute source coverage, eligible rows by day, current splitter support, and active-versus-inactive alerts on the same clean windows. Do not represent a zero-alert result from a few windows as a reliable false-positive rate. If the gate is still closed, leave all current models unchanged.

## Future unseen-fault holdout (only after a new candidate qualifies)

Freeze the new candidate and active artifact IDs before starting faults. Use sequential 360-second local faults, at least 120 seconds of recovery between them, and five-minute source-complete primary windows with at least 240 seconds of actual fault overlap:

1. `orders-api` error burst, `error_probability=0.15`, seed 8401.
2. `notifications-api` high latency, `delay_ms=300`, seed 8402.
3. `inventory-api` database slowdown, `delay_ms=250`, seed 8403.
4. `reporting-worker` queue backlog, `delay_ms=2000`, seed 8405; send 30 real report jobs near the start and 30 more after approximately three minutes, then verify queue depth and oldest-job age actually rose.

Require a verified injected signal and clean normal controls ending before the first fault or starting more than 60 minutes after the final recovery-labelled feature window, so the `features.v2` rolling history is clean. Compare candidate and active decisions without changing either during the holdout. The faults may support a later design iteration, but any tuning based on them requires another untouched holdout. No automatic activation follows this protocol.

Before these faults, compare three fixed input variants using only the fit and calibration days: (A) absolute base metrics only; (B) absolute, 15-minute relative and dependency latency inputs without time-of-day; (C) the current selector's absolute, relative, dependency and time-of-day inputs with its 12-feature limit. Record observed coverage, selected features and calibration-period normal alerts for each service. Choose any candidate variant and its threshold before looking at the later normal validation day or the four new faults. A better calibration result alone does not establish fault sensitivity. If the clean-data gate remains closed, do not fit any variant. Existing active artifacts remain unchanged throughout.
