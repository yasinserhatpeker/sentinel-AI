"""Read-only data quality and Isolation Forest input audit for local services."""

import json
from collections import Counter, defaultdict
from datetime import UTC, timedelta
from statistics import median

import numpy as np
from django.core.management.base import BaseCommand, CommandError

from demo.detection.isolation_forest import (
    MAX_MODEL_FEATURES, MODEL_FEATURE_NAMES, feature_vector,
    select_model_features, split_local_training_rows,
)
from demo.detection.training_data import normal_training_features
from demo.management.commands.model_data_growth import SERVICES, _parse_utc
from demo.models import DetectorModel, TelemetryFeature
from demo.telemetry_ingestion import FEATURE_SCHEMA_V2, feature_data_quality_report, feature_window_start


def _observed(value) -> bool:
    try:
        return value is not None and bool(np.isfinite(float(value)))
    except (TypeError, ValueError):
        return False


def _missing_counts(rows) -> dict[str, int]:
    return {
        name: sum(not _observed(feature_vector(row, (name,))[0]) for row in rows)
        for name in MODEL_FEATURE_NAMES
    }


def _traffic_periods(rows, eligible_starts) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        utc = row.window_start.astimezone(UTC)
        bucket = utc.replace(hour=(utc.hour // 6) * 6, minute=0, second=0, microsecond=0)
        groups[bucket].append(row)
    output = []
    for bucket, items in sorted(groups.items()):
        counts = [float(row.request_count) for row in items if _observed(row.request_count)]
        output.append({
            "start": bucket.isoformat(),
            "materialized_windows": len(items),
            "complete_source_windows": sum(row.source_window_count == 5 for row in items),
            "eligible_windows": sum(row.window_start in eligible_starts for row in items),
            "request_count_min": min(counts) if counts else None,
            "request_count_median": median(counts) if counts else None,
            "request_count_max": max(counts) if counts else None,
        })
    return output


def _selection_diagnostics(rows, selected_names) -> list[dict]:
    """Explain the current selector's result without fitting a detector."""
    selected_set = set(selected_names)
    selected_vectors = []
    selected_count = 0
    span = rows[-1].window_start - rows[0].window_start if rows else timedelta(0)
    output = []
    for name in MODEL_FEATURE_NAMES:
        values = np.asarray([feature_vector(row, (name,))[0] for row in rows], dtype=float)
        finite = np.isfinite(values)
        observed_count = int(np.count_nonzero(finite))
        reason = None
        if selected_count >= MAX_MODEL_FEATURES:
            reason = "not_considered_feature_limit"
        elif name.startswith("time.") and span < timedelta(days=1):
            reason = "time_span_below_24h"
        elif observed_count < max(10, int(np.ceil(len(rows) * 0.8))):
            reason = "observed_below_80_percent_or_10_rows"
        else:
            values[~finite] = float(np.median(values[finite]))
            if np.ptp(values) <= 1e-9:
                reason = "constant"
            elif any(abs(float(np.corrcoef(values, prior)[0, 1])) >= 0.98 for prior in selected_vectors):
                reason = "correlated_with_earlier_selected_feature"
            elif name in selected_set:
                reason = "selected"
                selected_vectors.append(values)
                selected_count += 1
            else:
                reason = "selection_unavailable"
        output.append({"name": name, "observed_fit_rows": observed_count, "fit_rows": len(rows), "reason": reason})
    return output


def feature_audit_report(*, service, start, end) -> dict:
    """Inspect stored aggregate features; never fit or score a model."""
    raw_rows = list(TelemetryFeature.objects.filter(
        schema_version=FEATURE_SCHEMA_V2, environment="local", service=service,
        window_start__gte=start, window_start__lt=end,
    ).order_by("window_start", "id"))
    eligible_rows = list(normal_training_features(
        environment="local", service=service, start=start, end=end,
    ))
    fit_rows, calibration_rows, validation_rows, split_strategy = split_local_training_rows(eligible_rows)
    active = DetectorModel.objects.filter(
        environment="local", service=service, detector_type="isolation_forest",
        status=DetectorModel.Status.ACTIVE,
    ).order_by("-activated_at", "-created_at").first()
    try:
        preview_names = list(select_model_features(fit_rows)) if fit_rows else []
    except ValueError:
        preview_names = []
    quality = feature_data_quality_report(environment="local", service=service, start=start, end=end)
    raw_by_day = dict(sorted(Counter(row.window_start.astimezone(UTC).date().isoformat() for row in raw_rows).items()))
    eligible_by_day = dict(sorted(Counter(row.window_start.astimezone(UTC).date().isoformat() for row in eligible_rows).items()))
    eligible_starts = {row.window_start for row in eligible_rows}
    return {
        "service": service,
        "environment": "local",
        "start": start.isoformat(), "end": end.isoformat(),
        "data_quality": {
            "expected_windows": quality["expected_window_count"],
            "materialized_windows": quality["sample_count"],
            "missing_windows": quality["sequence_gap_count"],
            "first_missing_windows": quality["sequence_gaps"],
            "missing_windows_truncated": quality["sequence_gaps_truncated"],
            "complete_source_windows": sum(row.source_window_count == 5 for row in raw_rows),
            "duplicate_windows": quality["duplicate_window_count"],
            "raw_windows_by_utc_day": raw_by_day,
            "eligible_windows_by_utc_day": eligible_by_day,
            "candidate_feature_missing_in_raw": _missing_counts(raw_rows),
            "candidate_feature_missing_in_fit": _missing_counts(fit_rows),
        },
        "traffic_periods_6h": _traffic_periods(raw_rows, eligible_starts),
        "training_split": {
            "strategy": split_strategy,
            "fit_rows": len(fit_rows),
            "calibration_rows": len(calibration_rows or []),
            "validation_rows": len(validation_rows),
        },
        "active_model": None if active is None else {
            "model_version": active.model_version,
            "detector_version": active.detector_version,
            "feature_count": len(active.feature_names),
            "feature_names": active.feature_names,
        },
        "fit_feature_preview": {
            "provisional": True,
            "row_count": len(fit_rows),
            "maximum_feature_count": MAX_MODEL_FEATURES,
            "selected_feature_names": preview_names,
            "candidate_features": _selection_diagnostics(fit_rows, preview_names),
        },
    }


class Command(BaseCommand):
    help = "Audit local feature completeness, traffic periods and active/preview model inputs (read-only)."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True, help="Inclusive UTC ISO-8601 timestamp")
        parser.add_argument("--end", help="Exclusive UTC ISO-8601 timestamp; defaults to now")
        parser.add_argument("--service", action="append", choices=SERVICES, help="Repeat for several services; defaults to all")

    def handle(self, *args, **options):
        from django.utils import timezone

        start = feature_window_start(_parse_utc(options["start"]))
        end = feature_window_start(_parse_utc(options["end"]) if options["end"] else timezone.now())
        if end <= start or end - start < timedelta(minutes=5) or end - start > timedelta(days=90):
            raise CommandError("model_feature_audit_range_invalid")
        reports = [feature_audit_report(service=service, start=start, end=end) for service in (options["service"] or SERVICES)]
        self.stdout.write(json.dumps(reports, indent=2, sort_keys=True))
