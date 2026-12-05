"""Data quality report for materialized feature windows."""


from __future__ import annotations

from datetime import datetime, timedelta

from django.db.models import Count
from django.utils import timezone

from ..models import TelemetryFeature
from .schema import FEATURE_SCHEMA_V2, FEATURE_WINDOW_MINUTES, FEATURE_V2_NAMES
from .features import feature_window_start


def feature_data_quality_report(
    *,
    environment: str,
    service: str,
    start: datetime,
    end: datetime,
) -> dict:
    """Return a bounded aggregate-only quality report for ``features.v2`` rows."""

    if timezone.is_naive(start) or timezone.is_naive(end):
        raise ValueError("feature_quality_range_must_be_utc_aware")
    normalized_start = feature_window_start(start)
    normalized_end = feature_window_start(end)
    if normalized_end <= normalized_start:
        raise ValueError("feature_quality_range_must_be_positive")
    if normalized_end - normalized_start > timedelta(days=90):
        raise ValueError("feature_quality_range_too_large")
    rows = list(
        TelemetryFeature.objects.filter(
            schema_version=FEATURE_SCHEMA_V2,
            environment=environment,
            service=service,
            window_start__gte=normalized_start,
            window_start__lt=normalized_end,
        ).order_by("window_start")
    )
    duplicate_windows = list(
        TelemetryFeature.objects.filter(
            schema_version=FEATURE_SCHEMA_V2,
            environment=environment,
            service=service,
            window_start__gte=normalized_start,
            window_start__lt=normalized_end,
        )
        .values("window_start")
        .annotate(row_count=Count("id"))
        .filter(row_count__gt=1)
    )
    expected_starts = []
    cursor = normalized_start
    while cursor < normalized_end:
        expected_starts.append(cursor)
        cursor += timedelta(minutes=FEATURE_WINDOW_MINUTES)
    observed_starts = {row.window_start for row in rows}
    missing_windows = [window for window in expected_starts if window not in observed_starts]
    missing_values = {
        name: sum(row.feature_values.get(name) is None for row in rows)
        for name in FEATURE_V2_NAMES
    }
    return {
        "schema_version": FEATURE_SCHEMA_V2,
        "environment": environment,
        "service": service,
        "start": normalized_start.isoformat(),
        "end": normalized_end.isoformat(),
        "sample_count": len(rows),
        "expected_window_count": len(expected_starts),
        "duplicate_window_count": len(duplicate_windows),
        "sequence_gap_count": len(missing_windows),
        "sequence_gaps": [window.isoformat() for window in missing_windows[:100]],
        "sequence_gaps_truncated": len(missing_windows) > 100,
        "missing_value_count": missing_values,
    }
