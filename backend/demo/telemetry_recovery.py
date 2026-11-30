"""Bounded, idempotent recovery from retained real local telemetry."""

from collections import defaultdict
from datetime import timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncMinute

from .models import TelemetryAggregate, TelemetryEvent, TelemetryFeature
from .telemetry_ingestion import (
    FEATURE_METRICS, FEATURE_SCHEMA_V2, aggregate_minute, feature_window_start,
    materialize_feature_window,
)


def repair_report(*, start, end, apply):
    """Replay only observed local minutes and source-backed incomplete features."""
    raw_counts = {
        row["minute"]: row["count"]
        for row in TelemetryEvent.objects.filter(
            environment="local", observed_at__gte=start, observed_at__lt=end,
        ).annotate(minute=TruncMinute("observed_at")).values("minute").annotate(
            count=Count("event_id"),
        )
    }
    aggregate_counts = {
        row["window_start"]: row["count"]
        for row in TelemetryAggregate.objects.filter(
            environment="local", window_start__gte=start, window_start__lt=end,
        ).values("window_start").annotate(count=Sum("event_count"))
    }
    incomplete_minutes = sorted(
        minute for minute, count in raw_counts.items()
        if aggregate_counts.get(minute, 0) < count
    )
    if apply:
        for minute in incomplete_minutes:
            aggregate_minute(minute, environment="local")

    feature_windows = sorted({
        feature_window_start(minute) for minute in raw_counts
        if feature_window_start(minute) + timedelta(minutes=5) <= end
    })
    observed_sources: dict[tuple, set] = defaultdict(set)
    if feature_windows:
        for row in TelemetryAggregate.objects.filter(
            environment="local", window_start__gte=feature_windows[0],
            window_start__lt=feature_windows[-1] + timedelta(minutes=5),
            metric_name__in=FEATURE_METRICS,
        ).values("window_start", "service").distinct():
            minute = row["window_start"]
            observed_sources[(feature_window_start(minute), row["service"])].add(minute)
    existing = {
        (row["window_start"], row["service"]): row["source_window_count"]
        for row in TelemetryFeature.objects.filter(
            schema_version=FEATURE_SCHEMA_V2, environment="local",
            window_start__gte=start, window_start__lt=end,
        ).values("window_start", "service", "source_window_count")
    }
    updated_features = 0
    sparse_windows = 0
    for window in feature_windows:
        counts = {
            service: len(minutes) for (source_window, service), minutes in observed_sources.items()
            if source_window == window
        }
        if not any(count >= 3 for count in counts.values()):
            sparse_windows += 1
            continue
        if apply and any(existing.get((window, service), 0) < count for service, count in counts.items()):
            updated_features += materialize_feature_window(
                window, environment="local", only_if_more_sources=True,
            )
    return {
        "environment": "local", "start": start.isoformat(), "end": end.isoformat(),
        "applied": apply, "raw_minutes": len(raw_counts),
        "incomplete_aggregate_minutes": len(incomplete_minutes),
        "completed_feature_windows_considered": len(feature_windows),
        "sparse_windows_without_three_source_minutes": sparse_windows,
        "feature_rows_updated": updated_features,
    }
