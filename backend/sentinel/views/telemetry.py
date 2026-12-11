"""Read endpoints for services, data quality, series, aggregates and traces."""

from django.db.models import F, Max, QuerySet, Sum
from django.utils import timezone
from datetime import datetime, timedelta
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from ..workspaces.resolution import WorkspaceScopedView

from ..auth.permissions import IsDashboardUser
from ..models import DetectionDecision, TechnicalEvidence, TelemetryAggregate, TelemetryEvent, TelemetryFeature
from ..serializers.telemetry import (
    SERIES_BUCKETS,
    SERIES_MAX_POINTS,
    TelemetryAggregateQuerySerializer,
    TelemetrySeriesQuerySerializer,
    TraceQuerySerializer,
    TelemetryServiceQuerySerializer,
    TelemetryQualityQuerySerializer,
)
from ..telemetry_pipeline import BASE_FEATURE_FIELDS, aggregate_minute, feature_data_quality_report, feature_window_start
from .common import IsSuperUser


class TraceDetailView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request, trace_id):
        if len(trace_id) != 32 or any(char not in "0123456789abcdefABCDEF" for char in trace_id):
            raise ValidationError("trace_id_invalid")
        serializer = TraceQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        records = TechnicalEvidence.objects.filter(
            environment=scope["environment"], trace_id=trace_id.lower(),
            observed_at__gte=scope["start"], observed_at__lt=scope["end"],
        )
        if scope["service"] != "*":
            records = records.filter(service=scope["service"])
        records = list(records.order_by("observed_at", "event_id")[:201])
        return Response({
            "schema_version": "traces.v1", "environment": scope["environment"],
            "trace_id": trace_id.lower(), "truncated": len(records) > 200,
            "events": [{
                "evidence_id": f"technical:{row.pk}", "service": row.service,
                "observed_at": row.observed_at, "kind": row.kind,
                "event_code": row.event_code, "severity": row.severity or None,
                "duration_ms": row.duration_ms, "deployment_id": row.deployment_id or None,
            } for row in records[:200]],
        })


class TelemetryServiceListView(WorkspaceScopedView):
    """Expose locally available aggregate services for an explicit environment."""

    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = TelemetryServiceQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        services = (
            TelemetryAggregate.objects.filter(environment=serializer.validated_data["environment"])
            .order_by("service")
            .values_list("service", flat=True)
            .distinct()
        )
        return Response({"environment": serializer.validated_data["environment"], "services": list(services)})


class TelemetryQualityView(WorkspaceScopedView):
    """Bounded, scoped source completeness and freshness for the selected service."""

    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = TelemetryQualityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        environment, service = scope["environment"], scope["service"]
        now = timezone.now()
        end = feature_window_start(now)
        durations = {"1h": timedelta(hours=1), "6h": timedelta(hours=6), "24h": timedelta(hours=24)}
        truncated = False
        if scope["range"] == "all":
            # The quality helper is capped at 90 days; expose that limit explicitly.
            oldest = TelemetryFeature.objects.filter(
                schema_version="features.v2", environment=environment, service=service,
            ).order_by("window_start").values_list("window_start", flat=True).first()
            start = max(oldest or end - timedelta(hours=24), end - timedelta(days=90))
            truncated = oldest is not None and oldest < start
        else:
            start = end - durations[scope["range"]]
        if start >= end:
            start = end - timedelta(minutes=5)
        quality = feature_data_quality_report(
            environment=environment, service=service, start=start, end=end,
        )
        latest_raw = TelemetryEvent.objects.filter(
            environment=environment, service=service,
        ).aggregate(value=Max("observed_at"))["value"]
        latest_complete = TelemetryFeature.objects.filter(
            schema_version="features.v2", environment=environment, service=service,
            source_window_count=5,
        ).aggregate(value=Max("window_start"))["value"]
        latest_complete_end = latest_complete + timedelta(minutes=5) if latest_complete else None
        cutoff = now - timedelta(minutes=15)
        if latest_raw is None or latest_raw < cutoff:
            freshness = "no_recent_raw_traffic"
        elif latest_complete_end is None or latest_complete_end < cutoff:
            freshness = "complete_feature_lag"
        else:
            freshness = "healthy"
        complete_count = TelemetryFeature.objects.filter(
            schema_version="features.v2", environment=environment, service=service,
            window_start__gte=start, window_start__lt=end, source_window_count=5,
        ).count()
        missing_metric_counts = {name: 0 for name in BASE_FEATURE_FIELDS}
        for row in TelemetryFeature.objects.filter(
            schema_version="features.v2", environment=environment, service=service,
            window_start__gte=start, window_start__lt=end,
        ).values(*BASE_FEATURE_FIELDS).iterator():
            for name in BASE_FEATURE_FIELDS:
                missing_metric_counts[name] += row[name] is None
        return Response({
            "schema_version": "quality.v1", "environment": environment, "service": service,
            "checked_at": now, "max_age_minutes": 15, "status": freshness,
            "range": scope["range"], "start": start, "end": end, "truncated": truncated,
            "latest_raw_at": latest_raw,
            "latest_complete_feature_end": latest_complete_end,
            "expected_windows": quality["expected_window_count"],
            "materialized_windows": quality["sample_count"],
            "complete_source_windows": complete_count,
            "missing_windows": quality["sequence_gap_count"],
            "missing_metric_counts": missing_metric_counts,
        })


class TelemetrySeriesView(WorkspaceScopedView):
    """One folded series per service, bucketed by time, for overview and detail charts.

    Never returns instances, dimension fingerprints or raw events. A bucket with no
    aggregate is listed in ``missing_buckets`` instead of being reported as zero.
    """

    permission_classes = [IsDashboardUser]
    max_decisions_per_bucket = 10

    def get(self, request):
        serializer = TelemetrySeriesQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        environment, metric = scope["environment"], scope["metric"]
        bucket_minutes = SERIES_BUCKETS[scope["bucket"]]
        bucket_seconds = bucket_minutes * 60
        start = _floor_to_bucket(scope["start"], bucket_seconds)
        end = scope["end"]

        services_query = TelemetryAggregate.objects.filter(environment=environment)
        if "service" in scope:
            if not services_query.filter(service=scope["service"]).exists():
                raise NotFound("telemetry_service_not_found")
            services = [scope["service"]]
        else:
            services = sorted(services_query.values_list("service", flat=True).distinct())

        minute_rows = (
            TelemetryAggregate.objects.filter(
                environment=environment,
                service__in=services,
                metric_name=metric,
                window_start__gte=start,
                window_start__lt=end,
            )
            .values("service", "window_start")
            .annotate(
                count=Sum("event_count"),
                weighted=Sum(F("average") * F("event_count")),
                p95=Max("p95"),
                maximum=Max("maximum"),
                unit=Max("unit"),
            )
            .order_by("service", "window_start")
        )
        buckets: dict[str, dict] = {}
        units: dict[str, str] = {}
        for row in minute_rows:
            key = _floor_to_bucket(row["window_start"], bucket_seconds)
            point = buckets.setdefault(row["service"], {}).setdefault(
                key, {"timestamp": key, "count": 0, "weighted": 0.0, "p95": None, "maximum": None}
            )
            point["count"] += row["count"] or 0
            point["weighted"] += row["weighted"] or 0.0
            point["p95"] = row["p95"] if point["p95"] is None else max(point["p95"], row["p95"])
            point["maximum"] = row["maximum"] if point["maximum"] is None else max(point["maximum"], row["maximum"])
            units[row["service"]] = row["unit"] or ""

        all_buckets = []
        cursor = start
        while cursor < end:
            all_buckets.append(cursor)
            cursor += timedelta(seconds=bucket_seconds)

        series = []
        for service in services:
            service_points = buckets.get(service, {})
            series.append(
                {
                    "service": service,
                    "unit": units.get(service, ""),
                    "points": [
                        {
                            "timestamp": point["timestamp"],
                            "count": point["count"],
                            "average": (point["weighted"] / point["count"]) if point["count"] else None,
                            "p95": point["p95"],
                            "maximum": point["maximum"],
                        }
                        for _, point in sorted(service_points.items())
                    ],
                    "missing_buckets": [moment for moment in all_buckets if moment not in service_points],
                }
            )

        decisions = (
            DetectionDecision.objects.filter(
                environment=environment,
                service__in=services,
                is_anomaly=True,
                feature__window_start__gte=start,
                feature__window_start__lt=end,
            )
            .values("id", "service", "feature__window_start")
            .order_by("feature__window_start", "service")[:SERIES_MAX_POINTS * self.max_decisions_per_bucket]
        )
        deviations: dict[tuple[str, object], list[str]] = {}
        for decision in decisions:
            key = (decision["service"], _floor_to_bucket(decision["feature__window_start"], bucket_seconds))
            ids = deviations.setdefault(key, [])
            if len(ids) < self.max_decisions_per_bucket:
                ids.append(str(decision["id"]))

        return Response(
            {
                "schema_version": "telemetry-series.v1",
                "environment": environment,
                "metric": metric,
                "start": start,
                "end": end,
                "bucket": scope["bucket"],
                "series": series,
                "deviations": [
                    {"service": service, "timestamp": moment, "decision_ids": ids}
                    for (service, moment), ids in sorted(deviations.items(), key=lambda item: (item[0][1], item[0][0]))
                ],
            }
        )


def _floor_to_bucket(moment, bucket_seconds: int):
    epoch = int(moment.timestamp())
    return datetime.fromtimestamp(epoch - epoch % bucket_seconds, tz=moment.tzinfo)


class TelemetryAggregateListView(WorkspaceScopedView):
    """Return bounded aggregate telemetry without disclosing raw events or dimensions."""

    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = TelemetryAggregateQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        # Background tasks maintain aggregates for operators; developer reads may
        # still trigger the local demo's immediate refresh behavior.
        if request.user.is_superuser:
            aggregate_minute(timezone.now().replace(second=0, microsecond=0))
        aggregates: QuerySet[TelemetryAggregate] = TelemetryAggregate.objects.filter(
            environment=scope["environment"],
            service=scope["service"],
            window_start__gte=scope["start"],
            window_start__lt=scope["end"],
        ).order_by("window_start", "metric_name", "instance")

        if not TelemetryAggregate.objects.filter(
            environment=scope["environment"], service=scope["service"]
        ).exists():
            raise NotFound("telemetry_service_not_found")

        points = [
            {
                "timestamp": aggregate.window_start,
                "metric": aggregate.metric_name,
                "unit": aggregate.unit,
                "count": aggregate.event_count,
                "minimum": aggregate.minimum,
                "maximum": aggregate.maximum,
                "average": aggregate.average,
                "last": aggregate.last_value,
                "p50": aggregate.p50,
                "p95": aggregate.p95,
                "p99": aggregate.p99,
            }
            for aggregate in aggregates
        ]
        metrics = {point["metric"] for point in points}
        groups = {
            "http": {"http.server.request_count", "http.server.error_rate", "http.server.duration"},
            "runtime": {"runtime.cpu.usage", "runtime.memory.usage"},
            "database": {"db.connection.usage", "db.query.duration"},
            "queue": {
                "queue.depth",
                "queue.oldest_message_age",
                "queue.enqueue_rate",
                "queue.dequeue_rate",
                "queue.failed_task_count",
            },
        }
        availability = {name: bool(required & metrics) for name, required in groups.items()}
        return Response(
            {
                "schema_version": "telemetry.v1",
                "scope": {
                    "environment": scope["environment"],
                    "service": scope["service"],
                    "start": scope["start"],
                    "end": scope["end"],
                },
                "availability": availability,
                "points": points,
            }
        )
