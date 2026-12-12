"""System overview shown on the dashboard home page."""

from django.db.models import Max, Q
from django.utils import timezone
from datetime import timedelta
from rest_framework.response import Response

from ..workspaces.service_map import service_dependencies
from ..workspaces.resolution import WorkspaceScopedView

from ..auth.permissions import IsDashboardUser
from ..faults.orchestration import complete_expired_recoveries
from ..models import DetectionDecision, FaultExperiment, Incident, TelemetryAggregate
from ..serializers.telemetry import TelemetryServiceQuerySerializer
from .common import _normalized_decision_score, _experiment_data


def _latest_aggregate_rows(environment: str) -> list[TelemetryAggregate]:
    """Rows of the most recent window for each (service, metric) pair.

    Two plain queries instead of a correlated subquery: the subquery ran once per
    aggregate row (about 846k locally, ~20 s); the grouped lookup is one pass.
    """

    latest_pairs = list(
        TelemetryAggregate.objects.filter(environment=environment)
        .values("service", "metric_name")
        .annotate(latest=Max("window_start"))
    )
    if not latest_pairs:
        return []
    condition = Q()
    for pair in latest_pairs:
        condition |= Q(service=pair["service"], metric_name=pair["metric_name"], window_start=pair["latest"])
    return list(
        TelemetryAggregate.objects.filter(environment=environment).filter(condition).order_by("service", "metric_name")
    )


class SystemOverviewView(WorkspaceScopedView):
    """Aggregate-only local system health; unavailable analysis is never reported as zero."""

    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = TelemetryServiceQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        environment = serializer.validated_data["environment"]
        # Operator reads must not advance the demo fault lifecycle.
        if request.user.is_superuser:
            complete_expired_recoveries(environment=environment)

        grouped: dict[str, dict[str, list[TelemetryAggregate]]] = {}
        for row in _latest_aggregate_rows(environment):
            grouped.setdefault(row.service, {}).setdefault(row.metric_name, []).append(row)

        now = timezone.now()
        freshness_cutoff = now - timedelta(minutes=15)
        anomaly_candidates = list(
            DetectionDecision.objects.filter(environment=environment, is_anomaly=True, feature__window_start__gte=freshness_cutoff)
            .select_related("feature")
            .order_by("-created_at")[:500]
        )
        anomaly_by_service: dict[str, DetectionDecision] = {}
        for candidate in anomaly_candidates:
            previous = anomaly_by_service.get(candidate.service)
            if previous is None or (_normalized_decision_score(candidate) or 0.0) > (_normalized_decision_score(previous) or 0.0):
                anomaly_by_service[candidate.service] = candidate

        active_faults = list(
            FaultExperiment.objects.filter(
                environment=environment,
                status__in=(FaultExperiment.Status.PENDING, FaultExperiment.Status.ACTIVE),
            ).order_by("-created_at")[:10]
        )
        recovering_faults = list(
            FaultExperiment.objects.filter(
                environment=environment,
                status=FaultExperiment.Status.RECOVERING,
            ).order_by("-created_at")[:10]
        )
        fault_by_service = {item.service: item for item in [*recovering_faults, *active_faults]}

        # Spec incident-signal-consistency: a service whose numbers settled while its incident is
        # still open reads "recovering", never "healthy", so the overview never says "all normal"
        # next to a running incident.
        open_incidents = Incident.objects.filter(environment=environment, status__in=(Incident.Status.OPEN, Incident.Status.INVESTIGATING))
        open_services = set(open_incidents.values_list("root_service", flat=True)) | set(
            open_incidents.values_list("memberships__decision__service", flat=True).distinct()
        )
        open_services.discard(None)

        def metric_rows(service: str, metric_name: str) -> list[TelemetryAggregate]:
            return grouped.get(service, {}).get(metric_name, [])

        def weighted_average(rows: list[TelemetryAggregate]) -> float | None:
            event_count = sum(row.event_count for row in rows)
            if not event_count:
                return None
            return sum(row.average * row.event_count for row in rows) / event_count

        def maximum(rows: list[TelemetryAggregate], field: str) -> float | None:
            return max((getattr(row, field) for row in rows), default=None)

        summary = []
        for service in sorted(grouped):
            request_rows = metric_rows(service, "http.server.request_count")
            error_rows = metric_rows(service, "http.server.error_rate")
            latency_rows = metric_rows(service, "http.server.duration")
            cpu_rows = metric_rows(service, "runtime.cpu.usage")
            memory_rows = metric_rows(service, "runtime.memory.usage")
            connection_rows = metric_rows(service, "db.connection.usage")
            query_rows = metric_rows(service, "db.query.duration")
            queue_rows = metric_rows(service, "queue.depth")
            queue_age_rows = metric_rows(service, "queue.oldest_message_age")
            failed_rows = metric_rows(service, "queue.failed_task_count")
            error_rate = weighted_average(error_rows)
            current_fault = fault_by_service.get(service)
            anomaly = anomaly_by_service.get(service)
            service_rows = [row for rows in grouped[service].values() for row in rows]
            last_window = max((row.window_start for row in service_rows), default=None)
            has_health_signal = any(row.window_start >= freshness_cutoff for row in [*error_rows, *queue_rows, *failed_rows])
            status_value = (
                "unknown" if last_window is None or last_window < freshness_cutoff or not has_health_signal
                else "degraded" if (error_rate or current_fault or anomaly)
                else "recovering" if service in open_services else "healthy"
            )
            summary.append(
                {
                    "service": service,
                    "status": status_value,
                    "last_window": last_window,
                    "request_count": sum(row.event_count for row in request_rows) if request_rows else None,
                    "error_rate_percent": error_rate * 100 if error_rate is not None else None,
                    "p95_latency_ms": maximum(latency_rows, "p95"),
                    "cpu_percent": weighted_average(cpu_rows),
                    "memory_mb": weighted_average(memory_rows),
                    "db_connections": maximum(connection_rows, "last_value"),
                    "db_query_p95_ms": maximum(query_rows, "p95"),
                    "queue_depth": maximum(queue_rows, "last_value"),
                    "queue_oldest_age_seconds": maximum(queue_age_rows, "last_value"),
                    "failed_task_count": sum(row.event_count for row in failed_rows) if failed_rows else None,
                    "anomaly": (
                        {
                            "score": _normalized_decision_score(anomaly),
                            "severity": anomaly.severity,
                            "detector_type": anomaly.detector_type,
                        }
                        if anomaly
                        else None
                    ),
                    "fault": _experiment_data(current_fault) if current_fault else None,
                }
            )
        slowest_item = max((item for item in summary if item["status"] != "unknown" and item["p95_latency_ms"] is not None), key=lambda item: item["p95_latency_ms"], default=None)
        busiest_item = max((item for item in summary if item["status"] != "unknown" and item["queue_depth"] is not None), key=lambda item: item["queue_depth"], default=None)
        slowest = ({"service": slowest_item["service"], "p95_latency_ms": slowest_item["p95_latency_ms"]} if slowest_item else None)
        busiest = ({"service": busiest_item["service"], "queue_depth": busiest_item["queue_depth"]} if busiest_item else None)
        anomaly = max(anomaly_candidates, key=lambda item: _normalized_decision_score(item) or 0.0, default=None)
        latest_completed_fault = FaultExperiment.objects.filter(environment=environment, status=FaultExperiment.Status.COMPLETED).order_by("-created_at").first()
        current_fault = (active_faults or recovering_faults or [None])[0]
        return Response({"schema_version": "overview.v4", "environment": environment, "services": summary, "healthy_service_count": sum(item["status"] == "healthy" for item in summary), "degraded_service_count": sum(item["status"] == "degraded" for item in summary), "recovering_service_count": sum(item["status"] == "recovering" for item in summary), "unknown_service_count": sum(item["status"] == "unknown" for item in summary), "slowest_service": slowest, "busiest_queue": busiest, "open_incidents": Incident.objects.filter(environment=environment, status__in=(Incident.Status.OPEN, Incident.Status.INVESTIGATING)).count(), "highest_anomaly_score": ({"service": anomaly.service, "score": _normalized_decision_score(anomaly), "raw_score": anomaly.score, "severity": anomaly.severity} if anomaly else None), "active_fault_count": len(active_faults), "recovering_fault_count": len(recovering_faults), "active_faults": [_experiment_data(item) for item in active_faults], "recovering_faults": [_experiment_data(item) for item in recovering_faults], "fault_context_available": bool(current_fault or latest_completed_fault), "latest_fault": (_experiment_data(current_fault) if current_fault else None), "latest_completed_fault": (_experiment_data(latest_completed_fault) if latest_completed_fault else None), "dependencies": [list(pair) for pair in service_dependencies()]})
