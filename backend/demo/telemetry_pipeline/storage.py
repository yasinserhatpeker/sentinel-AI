"""Raw metric event storage, minute aggregation and retention purge."""


from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import fmean

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from ..models import DeploymentEvent, TechnicalEvidence, TelemetryAggregate, TelemetryEvent
from ..workspaces.scope import current_workspace_id


def dimension_fingerprint(dimensions: dict[str, str]) -> str:
    canonical = json.dumps(dimensions, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def persist_metric_events(events: list[dict]) -> tuple[int, int]:
    """Insert normalized events atomically; existing event IDs are harmless re-delivery."""

    normalized = [
        TelemetryEvent(
            event_id=event["event_id"],
            schema_version="telemetry.v1",
            observed_at=event["observed_at"],
            environment=event["context"]["environment"],
            service=event["context"]["service"],
            instance=event["context"]["instance"],
            deployment_id=event["context"].get("deployment_id", ""),
            trace_id=event["context"].get("trace_id", ""),
            metric_name=event["metric"]["name"],
            metric_value=event["metric"]["value"],
            unit=event["metric"].get("unit", ""),
            dimensions=event.get("dimensions", {}),
            dimensions_fingerprint=dimension_fingerprint(event.get("dimensions", {})),
        )
        for event in events
    ]
    event_ids = [event.event_id for event in normalized]

    with transaction.atomic():
        existing = TelemetryEvent.objects.filter(event_id__in=event_ids).count()
        TelemetryEvent.objects.bulk_create(normalized, ignore_conflicts=True)

    return len(normalized) - existing, existing


def percentile(values: list[float], rank: float) -> float:
    """Linear interpolation percentile with a deterministic small-batch definition."""

    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * rank
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + ((ordered[upper] - ordered[lower]) * (position - lower))


def aggregate_minute(
    window_start: datetime, *, wait_for_lock: bool = True, environment: str | None = None,
) -> int:
    """Upsert aggregate rows for one UTC minute; safe to re-run for the same window."""

    if timezone.is_naive(window_start):
        raise ValueError("window_start_must_be_utc_aware")
    start = window_start.astimezone(UTC).replace(second=0, microsecond=0)
    end = start + timedelta(minutes=1)
    # Telemetry arrives from several services concurrently. Serialise updates
    # for the same minute so update_or_create cannot race on the unique scope.
    lock_key = int.from_bytes(
        hashlib.sha256(f"{current_workspace_id()}:{start.isoformat()}".encode("utf-8")).digest()[:8],
        byteorder="big",
        signed=True,
    )
    with transaction.atomic():
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                lock_function = "pg_advisory_xact_lock" if wait_for_lock else "pg_try_advisory_xact_lock"
                cursor.execute(f"SELECT {lock_function}(%s)", [lock_key])
                if not wait_for_lock and not cursor.fetchone()[0]:
                    return 0
        return _aggregate_minute_locked(start, end, environment=environment)


def _aggregate_minute_locked(start: datetime, end: datetime, *, environment: str | None = None) -> int:
    """Recompute one minute while the caller holds its advisory lock."""

    groups: dict[tuple, list[TelemetryEvent]] = defaultdict(list)

    events = TelemetryEvent.objects.filter(observed_at__gte=start, observed_at__lt=end)
    if environment is not None:
        events = events.filter(environment=environment)
    for event in events.order_by(
        "observed_at", "event_id"
    ):
        groups[
            (
                event.environment,
                event.service,
                event.instance,
                event.deployment_id,
                event.metric_name,
                event.unit,
                event.dimensions_fingerprint,
            )
        ].append(event)

    for scope, events in groups.items():
        values = [event.metric_value for event in events]
        defaults = {
            "event_count": len(values),
            "minimum": min(values),
            "maximum": max(values),
            "average": fmean(values),
            "last_value": values[-1],
            "p50": percentile(values, 0.50),
            "p95": percentile(values, 0.95),
            "p99": percentile(values, 0.99),
        }
        TelemetryAggregate.objects.update_or_create(
            window_start=start,
            environment=scope[0],
            service=scope[1],
            instance=scope[2],
            deployment_id=scope[3],
            metric_name=scope[4],
            unit=scope[5],
            dimensions_fingerprint=scope[6],
            defaults=defaults,
        )
    return len(groups)


def completed_minute_start(now: datetime | None = None) -> datetime:
    current = now or timezone.now()
    return (current - timedelta(minutes=2)).replace(second=0, microsecond=0)


def purge_expired_events(now: datetime | None = None) -> int:
    cutoff = (now or timezone.now()) - timedelta(days=settings.RAW_TELEMETRY_RETENTION_DAYS)
    metric_count, _ = TelemetryEvent.objects.filter(ingested_at__lt=cutoff).delete()
    evidence_count, _ = TechnicalEvidence.objects.filter(ingested_at__lt=cutoff).delete()
    deployment_count, _ = DeploymentEvent.objects.filter(deployed_at__lt=cutoff).delete()
    return metric_count + evidence_count + deployment_count
