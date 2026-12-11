"""Five-minute feature windows built from minute aggregates."""


from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import fmean, pstdev

from django.utils import timezone

from ..models import TelemetryAggregate, TelemetryFeature
from ..workspaces.service_map import service_dependencies
from .schema import FEATURE_SCHEMA_V1, FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3, FEATURE_WINDOW_MINUTES, FEATURE_V2_LAG_WINDOWS, FEATURE_V2_ROLLING_WINDOWS, BASE_FEATURE_FIELDS, EXTRA_FEATURE_FIELDS, QUEUE_EVENT_COUNTERS, DEPENDENCY_SUMMARY_FIELDS, FEATURE_METRICS, FEATURE_V2_NAMES


def feature_window_start(value: datetime) -> datetime:
    """Return the UTC five-minute feature window containing ``value``."""

    if timezone.is_naive(value):
        raise ValueError("feature_window_must_be_utc_aware")
    normalized = value.astimezone(UTC).replace(second=0, microsecond=0)
    return normalized - timedelta(minutes=normalized.minute % FEATURE_WINDOW_MINUTES)


def _weighted_average(rows: list[TelemetryAggregate]) -> float | None:
    if not rows:
        return None
    total_count = sum(row.event_count for row in rows)
    if not total_count:
        return None
    return sum(row.average * row.event_count for row in rows) / total_count


def _maximum(rows: list[TelemetryAggregate], field: str) -> float | None:
    return max((getattr(row, field) for row in rows), default=None)


def _event_total(rows: list[TelemetryAggregate]) -> float | None:
    return float(sum(row.event_count for row in rows)) if rows else None


def _queue_counter(metrics: dict[str, list[TelemetryAggregate]], metric_name: str) -> float | None:
    total = _event_total(metrics[metric_name])
    if total is None and any(metrics[name] for name in metrics if name.startswith("queue.")):
        return 0.0
    return total


def _base_feature_defaults(metrics: dict[str, list[TelemetryAggregate]], source_window_count: int) -> dict:
    return {
        "source_window_count": source_window_count,
        "request_count": _event_total(metrics["http.server.request_count"]),
        "error_rate": _weighted_average(metrics["http.server.error_rate"]),
        "latency_p95_ms": _maximum(metrics["http.server.duration"], "p95"),
        "cpu_average": _weighted_average(metrics["runtime.cpu.usage"]),
        "memory_average_mb": _weighted_average(metrics["runtime.memory.usage"]),
        "db_query_p95_ms": _maximum(metrics["db.query.duration"], "p95"),
        "db_query_count": _event_total(metrics["db.query.duration"]),
        "queue_depth_max": _maximum(metrics["queue.depth"], "last_value"),
        "queue_oldest_age_max_seconds": _maximum(metrics["queue.oldest_message_age"], "last_value"),
        **{field: _queue_counter(metrics, name) for field, name in QUEUE_EVENT_COUNTERS.items()},
    }


def _cyclic_time_values(window_start: datetime) -> dict[str, float]:
    hour = window_start.hour + (window_start.minute / 60)
    hour_angle = 2 * math.pi * hour / 24
    weekday_angle = 2 * math.pi * window_start.weekday() / 7
    return {
        "time.hour_sin": math.sin(hour_angle),
        "time.hour_cos": math.cos(hour_angle),
        "time.weekday_sin": math.sin(weekday_angle),
        "time.weekday_cos": math.cos(weekday_angle),
    }


def _nullable_summary(values: list[float | None]) -> tuple[float | None, float | None, float | None, float | None]:
    observed = [float(value) for value in values if value is not None]
    if not observed:
        return None, None, None, None
    return fmean(observed), pstdev(observed), min(observed), max(observed)


def _dependency_services(service: str, direction: str, dependencies: tuple[tuple[str, str], ...]) -> tuple[str, ...]:
    if direction == "upstream":
        return tuple(upstream for upstream, downstream in dependencies if downstream == service)
    return tuple(downstream for upstream, downstream in dependencies if upstream == service)


def _dependency_values(
    current: TelemetryFeature,
    features_by_service: dict[str, TelemetryFeature],
    direction: str,
    dependencies: tuple[tuple[str, str], ...],
) -> dict[str, float | None]:
    services = _dependency_services(current.service, direction, dependencies)
    rows = [features_by_service[service] for service in services if service in features_by_service]
    values: dict[str, float | None] = {f"dependency.{direction}.service_count": float(len(rows))}
    for field in DEPENDENCY_SUMMARY_FIELDS:
        observed = [getattr(row, field) for row in rows if getattr(row, field) is not None]
        values[f"dependency.{direction}.{field}.mean"] = fmean(observed) if observed else None
        values[f"dependency.{direction}.{field}.max"] = max(observed) if observed else None

    latency_mean = values[f"dependency.{direction}.latency_p95_ms.mean"]
    error_mean = values[f"dependency.{direction}.error_rate.mean"]
    values[f"dependency.{direction}.latency_delta_ms"] = (
        current.latency_p95_ms - latency_mean
        if current.latency_p95_ms is not None and latency_mean is not None
        else None
    )
    values[f"dependency.{direction}.error_rate_delta"] = (
        current.error_rate - error_mean
        if current.error_rate is not None and error_mean is not None
        else None
    )
    return values


def build_feature_v2_values(
    feature: TelemetryFeature,
    *,
    history: list[TelemetryFeature],
    features_by_service: dict[str, TelemetryFeature],
    dependencies: tuple[tuple[str, str], ...] | None = None,
) -> dict[str, float | None]:
    """Build fixed temporal/dependency context from completed windows only.

    ``dependencies`` are the project's ``(caller, called)`` pairs from its service map; read
    from the active project when not given.
    """
    if dependencies is None:
        from ..workspaces.service_map import service_dependencies

        dependencies = service_dependencies()

    prior_by_start = {row.window_start: row for row in history if row.window_start < feature.window_start}
    values: dict[str, float | None] = {name: None for name in FEATURE_V2_NAMES}
    values.update(_cyclic_time_values(feature.window_start))

    for lag_windows in FEATURE_V2_LAG_WINDOWS:
        lag_minutes = lag_windows * FEATURE_WINDOW_MINUTES
        prior = prior_by_start.get(feature.window_start - timedelta(minutes=lag_minutes))
        for field in BASE_FEATURE_FIELDS:
            values[f"lag_{lag_minutes}m.{field}"] = getattr(prior, field) if prior else None

    for rolling_windows in FEATURE_V2_ROLLING_WINDOWS:
        rolling_minutes = rolling_windows * FEATURE_WINDOW_MINUTES
        lower_bound = feature.window_start - timedelta(minutes=rolling_minutes)
        rows = [row for row in history if lower_bound <= row.window_start < feature.window_start]
        for field in BASE_FEATURE_FIELDS:
            mean, std, minimum, maximum = _nullable_summary([getattr(row, field) for row in rows])
            prefix = f"rolling_{rolling_minutes}m.{field}"
            values[f"{prefix}.mean"] = mean
            values[f"{prefix}.std"] = std
            values[f"{prefix}.min"] = minimum
            values[f"{prefix}.max"] = maximum

    values.update(_dependency_values(feature, features_by_service, "upstream", dependencies))
    values.update(_dependency_values(feature, features_by_service, "downstream", dependencies))
    if tuple(values) != FEATURE_V2_NAMES:
        raise ValueError("features_v2_contract_mismatch")
    return values


def materialize_feature_window(
    window_start: datetime, *, environment: str | None = None,
    only_if_more_sources: bool = False,
) -> int:
    """Upsert v1 plus fixed-context v2 vectors for one completed five-minute window."""

    start = feature_window_start(window_start)
    end = start + timedelta(minutes=FEATURE_WINDOW_MINUTES)
    by_service: dict[tuple[str, str], dict[str, list[TelemetryAggregate]]] = defaultdict(lambda: defaultdict(list))
    aggregates = TelemetryAggregate.objects.filter(
        window_start__gte=start,
        window_start__lt=end,
        metric_name__in=FEATURE_METRICS,
    ).order_by("environment", "service", "window_start", "metric_name", "instance", "dimensions_fingerprint")
    if environment is not None:
        aggregates = aggregates.filter(environment=environment)
    for aggregate in aggregates:
        by_service[(aggregate.environment, aggregate.service)][aggregate.metric_name].append(aggregate)

    materialized = 0
    updated_keys: set[tuple[str, str]] = set()
    for (row_environment, service), metrics in by_service.items():
        source_windows = {row.window_start for rows in metrics.values() for row in rows}
        if only_if_more_sources:
            existing = TelemetryFeature.objects.filter(
                schema_version=FEATURE_SCHEMA_V2, window_start=start,
                environment=row_environment, service=service,
            ).first()
            if existing is not None and existing.source_window_count >= len(source_windows):
                continue
        base_defaults = _base_feature_defaults(metrics, len(source_windows))
        TelemetryFeature.objects.update_or_create(
            schema_version=FEATURE_SCHEMA_V1,
            window_start=start,
            environment=row_environment,
            service=service,
            defaults={**base_defaults, "feature_values": {}},
        )
        TelemetryFeature.objects.update_or_create(
            schema_version=FEATURE_SCHEMA_V2,
            window_start=start,
            environment=row_environment,
            service=service,
            defaults={**base_defaults, "feature_values": {}},
        )
        materialized += 1
        updated_keys.add((row_environment, service))

    v2_query = TelemetryFeature.objects.filter(schema_version=FEATURE_SCHEMA_V2, window_start=start)
    if environment is not None:
        v2_query = v2_query.filter(environment=environment)
    v2_rows = list(v2_query.order_by("environment", "service"))
    dependencies = service_dependencies() if v2_rows else ()
    for feature in v2_rows:
        if only_if_more_sources and (feature.environment, feature.service) not in updated_keys:
            continue
        history = list(
            TelemetryFeature.objects.filter(
                schema_version=FEATURE_SCHEMA_V2,
                environment=feature.environment,
                service=feature.service,
                window_start__gte=feature.window_start - timedelta(minutes=60),
                window_start__lt=feature.window_start,
            ).order_by("window_start")
        )
        peers = {
            row.service: row
            for row in v2_rows
            if row.environment == feature.environment
        }
        feature.feature_values = build_feature_v2_values(
            feature,
            history=history,
            features_by_service=peers,
            dependencies=dependencies,
        )
        feature.save(update_fields=("feature_values", "materialized_at"))
    materialize_corrected_queue_window(start, environment=environment, only_if_more_sources=only_if_more_sources)
    return materialized


def materialize_corrected_queue_window(
    window_start: datetime, *, environment: str | None = None,
    only_if_more_sources: bool = False,
) -> int:
    """Build v3 from preserved v2 rows, using actual within-minute queue peaks.

    The v2 rows and their persisted detector decisions are never rewritten by
    this function. Calling it chronologically also reconstructs v3 history.
    """

    start = feature_window_start(window_start)
    end = start + timedelta(minutes=FEATURE_WINDOW_MINUTES)
    v2_query = TelemetryFeature.objects.filter(schema_version=FEATURE_SCHEMA_V2, window_start=start)
    if environment is not None:
        v2_query = v2_query.filter(environment=environment)
    v2_rows = list(v2_query.order_by("environment", "service"))
    if not v2_rows:
        return 0
    queue_rows = TelemetryAggregate.objects.filter(
        window_start__gte=start, window_start__lt=end,
        metric_name__in=("queue.depth", "queue.oldest_message_age"),
    )
    if environment is not None:
        queue_rows = queue_rows.filter(environment=environment)
    peaks: dict[tuple[str, str, str], float] = {}
    for row in queue_rows:
        key = (row.environment, row.service, row.metric_name)
        peaks[key] = max(peaks.get(key, float("-inf")), row.maximum)
    changed: set[tuple[str, str]] = set()
    for source in v2_rows:
        existing = TelemetryFeature.objects.filter(
            schema_version=FEATURE_SCHEMA_V3, environment=source.environment,
            service=source.service, window_start=start,
        ).first()
        if only_if_more_sources and existing and existing.source_window_count >= source.source_window_count:
            continue
        defaults = {field: getattr(source, field) for field in (*BASE_FEATURE_FIELDS, *EXTRA_FEATURE_FIELDS)}
        defaults.update({
            "source_window_count": source.source_window_count,
            "queue_depth_max": peaks.get((source.environment, source.service, "queue.depth")),
            "queue_oldest_age_max_seconds": peaks.get((source.environment, source.service, "queue.oldest_message_age")),
            "feature_values": {},
        })
        TelemetryFeature.objects.update_or_create(
            schema_version=FEATURE_SCHEMA_V3, environment=source.environment,
            service=source.service, window_start=start, defaults=defaults,
        )
        changed.add((source.environment, source.service))
    v3_query = TelemetryFeature.objects.filter(schema_version=FEATURE_SCHEMA_V3, window_start=start)
    if environment is not None:
        v3_query = v3_query.filter(environment=environment)
    peers = list(v3_query.order_by("environment", "service"))
    dependencies = service_dependencies() if peers else ()
    for feature in peers:
        if (feature.environment, feature.service) not in changed:
            continue
        history = list(TelemetryFeature.objects.filter(
            schema_version=FEATURE_SCHEMA_V3, environment=feature.environment,
            service=feature.service,
            window_start__gte=feature.window_start - timedelta(minutes=60),
            window_start__lt=feature.window_start,
        ).order_by("window_start"))
        feature.feature_values = build_feature_v2_values(
            feature, history=history,
            features_by_service={row.service: row for row in peers if row.environment == feature.environment},
            dependencies=dependencies,
        )
        feature.save(update_fields=("feature_values", "materialized_at"))
    return len(changed)


def backfill_feature_windows(start: datetime, end: datetime) -> int:
    """Materialize every five-minute window in a bounded UTC range, safely on retry."""

    if timezone.is_naive(start) or timezone.is_naive(end):
        raise ValueError("feature_backfill_range_must_be_utc_aware")
    window = feature_window_start(start)
    upper_bound = feature_window_start(end)
    materialized = 0
    while window <= upper_bound:
        materialized += materialize_feature_window(window)
        window += timedelta(minutes=FEATURE_WINDOW_MINUTES)
    return materialized
