import logging

from django.core.cache import cache
from django.http import HttpResponse
from google.rpc import status_pb2
from django.db import transaction
from django.db.models import Case, F, IntegerField, Max, OuterRef, Q, QuerySet, Subquery, Sum, Value, When
from django.utils import timezone
from datetime import datetime, timedelta
from rest_framework import permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from .machine_authentication import DemoTelemetryTokenAuthentication, OtlpIngestKeyAuthentication
from .access import IsDashboardUser, IsDeveloperOrMachine, IsOtlpCollector
from . import otlp_ingestion
from .exceptions import AnalysisReadinessConflict
from .detection.base import normalize_positive_score, normalize_signed_score
from .detection.isolation_forest import activate_model, train_isolation_forest
from .detection.promotion import promotion_review
from .detection.readiness import model_data_readiness
from .detection.sequences import materialize_sequence_journals, train_lstm_prototype
from .faults import complete_expired_recoveries, repeat_experiment, start_experiment, stop_experiment
from .models import DetectionDecision, DetectorEvaluation, DetectorModel, FaultExperiment, Incident, IncidentAnalysis, Order, TechnicalEvidence, TelemetryAggregate, TelemetryEvent, TelemetryFeature
from .incidents import transition_incident
from .incident_analysis import build_incident_context, persist_technical_evidence
from .serializers import (
    BoundedAnalysisQuerySerializer,
    IncidentActionSerializer,
    IncidentQuerySerializer,
    IncidentStatusSerializer,
    FaultExperimentCreateSerializer,
    LocalEnvironmentSerializer,
    LstmPrototypeTrainSerializer,
    ModelTrainSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    SERIES_BUCKETS,
    SERIES_MAX_POINTS,
    TelemetryAggregateQuerySerializer,
    TelemetrySeriesQuerySerializer,
    TelemetryBatchSerializer,
    TechnicalEvidenceBatchSerializer,
    TraceQuerySerializer,
    TelemetryServiceQuerySerializer,
    TelemetryQualityQuerySerializer,
)
from .tasks import generate_order_report
from .telemetry import record_report_task_enqueued
from .telemetry_ingestion import BASE_FEATURE_FIELDS, aggregate_minute, feature_data_quality_report, feature_window_start, persist_metric_events



logger = logging.getLogger(__name__)

class IsSuperUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active and request.user.is_superuser)


def _decision_data(decision: DetectionDecision, *, detail: bool = False) -> dict:
    normalized_score = _normalized_decision_score(decision)
    data = {
        "id": str(decision.pk), "environment": decision.environment, "service": decision.service,
        "window_start": decision.feature.window_start, "detector_type": decision.detector_type,
        "detector_version": decision.detector_version, "configuration_version": decision.configuration_version,
        "model_version": decision.model_version or None, "score": normalized_score,
        "threshold": 0.5 if normalized_score is not None else None,
        "raw_score": decision.score, "raw_threshold": decision.threshold,
        "is_anomaly": decision.is_anomaly, "severity": decision.severity, "reasons": decision.reasons,
    }
    if detail:
        data["evidence"] = {
            "feature_id": decision.feature_id, "feature_schema_version": decision.feature.schema_version,
            "request_count": decision.feature.request_count, "error_rate": decision.feature.error_rate,
            "latency_p95_ms": decision.feature.latency_p95_ms, "cpu_average": decision.feature.cpu_average,
            "db_query_p95_ms": decision.feature.db_query_p95_ms, "queue_depth_max": decision.feature.queue_depth_max,
        }
    return data


def _normalized_decision_score(decision: DetectionDecision) -> float | None:
    if decision.normalized_score is not None:
        return decision.normalized_score
    if decision.detector_type == "isolation_forest":
        return normalize_signed_score(decision.score)
    return normalize_positive_score(decision.score, decision.threshold)


def _model_data(model: DetectorModel) -> dict:
    return {
        "id": str(model.pk), "model_version": model.model_version, "detector_type": model.detector_type,
        "detector_version": model.detector_version, "feature_schema_version": model.feature_schema_version,
        "environment": model.environment, "service": model.service, "status": model.status,
        "configuration": model.configuration, "feature_count": len(model.feature_names),
        "sample_count": model.sample_count, "trained_from": model.trained_from,
        "trained_until": model.trained_until, "created_at": model.created_at, "activated_at": model.activated_at,
        "artifact_available": bool(model.artifact_path),
    }


def _experiment_data(experiment: FaultExperiment) -> dict:
    return {
        "id": str(experiment.pk), "environment": experiment.environment, "service": experiment.service,
        "fault_type": experiment.fault_type, "status": experiment.status, "parameters": experiment.parameters,
        "duration_seconds": experiment.duration_seconds, "seed": experiment.seed,
        "created_by": experiment.created_by_id, "repeated_from": str(experiment.repeated_from_id) if experiment.repeated_from_id else None,
        "created_at": experiment.created_at, "started_at": experiment.started_at, "expires_at": experiment.expires_at,
        "stopped_at": experiment.stopped_at, "recovery_until": experiment.recovery_until,
        "failure_reason": experiment.failure_reason or None,
    }


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class OrderCreateView(APIView):
    permission_classes = [IsSuperUser]

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save(status=Order.Status.REPORT_QUEUED)
        cache.set(f"demo-order:{order.id}", order.reference, timeout=300)
        task = generate_order_report.delay(str(order.id))
        record_report_task_enqueued()
        return Response(
            {"order": OrderSerializer(order).data, "report_task_id": task.id},
            status=status.HTTP_201_CREATED,
        )


class TelemetryIngestView(APIView):
    # Browser users retain JWT access; local demo containers use a secret-derived signature.
    authentication_classes = [DemoTelemetryTokenAuthentication, JWTAuthentication]
    permission_classes = [IsDeveloperOrMachine]

    def post(self, request):
        serializer = TelemetryBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        events = serializer.validated_data["events"]
        inserted, duplicates = persist_metric_events(events)
        # Keep the local dashboard responsive after a genuine service request.
        # Debounce concurrent service bursts and never make ingest requests wait
        # behind the same PostgreSQL advisory lock. Dashboard reads perform one
        # authoritative recomputation after the burst.
        for window in {event["observed_at"].replace(second=0, microsecond=0) for event in events}:
            cache_key = f"telemetry:inline-aggregate:{window.isoformat()}"
            if cache.add(cache_key, "1", timeout=1):
                aggregate_minute(window, wait_for_lock=False)
        return Response(
            {
                "schema_version": serializer.validated_data["schema_version"],
                "accepted": inserted,
                "duplicates": duplicates,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class _OtlpIngestView(APIView):
    """OTLP/HTTP protobuf receiver; converts to telemetry.v1 and technical evidence."""

    authentication_classes = [OtlpIngestKeyAuthentication]
    permission_classes = [IsOtlpCollector]
    signal = ""

    def convert(self, body: bytes) -> otlp_ingestion.Conversion:
        raise NotImplementedError

    def encode(self, conversion: otlp_ingestion.Conversion) -> bytes:
        raise NotImplementedError

    def post(self, request):
        try:
            declared = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            declared = 0
        try:
            if declared > otlp_ingestion.MAX_BODY_BYTES:
                raise otlp_ingestion.OtlpRequestError(413, "otlp_body_too_large")
            body = otlp_ingestion.read_body(
                request.body, request.META.get("CONTENT_TYPE", ""), request.META.get("HTTP_CONTENT_ENCODING", ""),
            )
            conversion = self.convert(body)
        except otlp_ingestion.OtlpRequestError as error:
            logger.info("otlp_ingest_rejected signal=%s status=%s code=%s", self.signal, error.status, error.code)
            return HttpResponse(
                status_pb2.Status(code=3, message=error.code).SerializeToString(),
                status=error.status, content_type=otlp_ingestion.OTLP_CONTENT_TYPE,
            )
        accepted = duplicates = 0
        with transaction.atomic():
            events = conversion.metric_events
            for start in range(0, len(events), 100):
                inserted, repeated = persist_metric_events(events[start:start + 100])
                accepted += inserted
                duplicates += repeated
            if conversion.evidence:
                persist_technical_evidence(conversion.evidence)
        for window in {event["observed_at"].replace(second=0, microsecond=0) for event in conversion.metric_events}:
            cache_key = f"telemetry:inline-aggregate:{window.isoformat()}"
            if cache.add(cache_key, "1", timeout=1):
                aggregate_minute(window, wait_for_lock=False)
        services = sorted({event["context"]["service"] for event in conversion.metric_events})[:10]
        logger.info(
            "otlp_ingest signal=%s accepted=%s duplicates=%s rejected=%s services=%s",
            self.signal, accepted, duplicates, conversion.rejected, ",".join(services),
        )
        return HttpResponse(self.encode(conversion), status=200, content_type=otlp_ingestion.OTLP_CONTENT_TYPE)


class OtlpTracesView(_OtlpIngestView):
    signal = "traces"

    def convert(self, body):
        return otlp_ingestion.convert_traces(body)

    def encode(self, conversion):
        return otlp_ingestion.trace_response(conversion)


class OtlpMetricsView(_OtlpIngestView):
    signal = "metrics"

    def convert(self, body):
        return otlp_ingestion.convert_metrics(body)

    def encode(self, conversion):
        return otlp_ingestion.metrics_response(conversion)


class TechnicalEvidenceIngestView(APIView):
    authentication_classes = [DemoTelemetryTokenAuthentication, JWTAuthentication]
    permission_classes = [IsDeveloperOrMachine]

    def post(self, request):
        serializer = TechnicalEvidenceBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        accepted, duplicates = persist_technical_evidence(serializer.validated_data["events"])
        return Response({"schema_version": "technical-evidence.v1", "accepted": accepted, "duplicates": duplicates}, status=status.HTTP_202_ACCEPTED)


class TraceDetailView(APIView):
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


def _incident_data(incident: Incident, *, detail: bool = False) -> dict:
    memberships = list(incident.memberships.select_related("decision__feature").order_by("decision__feature__window_start", "decision_id")[:100])
    services = sorted({member.decision.service for member in memberships})
    data = {
        "id": str(incident.pk), "environment": incident.environment,
        "root_service": incident.root_service, "services": services,
        "status": incident.status, "severity": incident.severity,
        "started_at": incident.started_at, "last_seen_at": incident.last_seen_at,
        "resolved_at": incident.resolved_at, "correlation_version": incident.correlation_version,
        "anomaly_count": incident.memberships.count(),
    }
    if not detail:
        # Additive list field: latest analysis status, annotated by IncidentListView.
        data["analysis_status"] = getattr(incident, "latest_analysis_status", None)
    if detail:
        data["anomalies"] = [
            {"decision_id": str(member.decision_id), "service": member.decision.service,
             "window_start": member.decision.feature.window_start,
             "severity": member.decision.severity, "detector_type": member.decision.detector_type,
             "correlation_reason": member.correlation_reason}
            for member in memberships
        ]
        data["timeline"] = [
            {"event_type": event.event_type, "occurred_at": event.occurred_at,
             "actor": event.actor, "decision_id": str(event.decision_id) if event.decision_id else None,
             "details": event.details}
            for event in incident.timeline.all().order_by("occurred_at", "id")[:100]
        ]
        data["context"] = build_incident_context(incident)
        analysis = incident.analyses.order_by("-created_at").first()
        data["analysis"] = {
            "id": str(analysis.pk), "status": analysis.status,
            "provider_model": analysis.provider_model or None,
            "result": analysis.result if analysis.status == IncidentAnalysis.Status.COMPLETE else None,
            "failure_code": analysis.failure_code or None,
            "created_at": analysis.created_at, "completed_at": analysis.completed_at,
        } if analysis else None
    return data


class IncidentListView(APIView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = IncidentQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        incidents = Incident.objects.filter(
            environment=scope["environment"], started_at__lt=scope["end"],
        ).filter(
            Q(status__in=(Incident.Status.OPEN, Incident.Status.INVESTIGATING))
            | Q(last_seen_at__gte=scope["start"]),
        )
        if scope["service"] != "*":
            incidents = incidents.filter(memberships__decision__service=scope["service"])
        incidents = incidents.annotate(priority=Case(
            When(status=Incident.Status.OPEN, then=Value(0)),
            When(status=Incident.Status.INVESTIGATING, then=Value(1)),
            default=Value(2), output_field=IntegerField(),
        ), latest_analysis_status=Subquery(
            IncidentAnalysis.objects.filter(incident=OuterRef("pk")).order_by("-created_at", "-id").values("status")[:1],
        )).distinct().order_by("priority", "-last_seen_at", "id")[:scope["limit"]]
        return Response({"schema_version": "incidents.v1", "results": [_incident_data(item) for item in incidents]})


class IncidentScopedView(APIView):
    permission_classes = [IsDashboardUser]

    def scoped_incident(self, request, incident_id, *, body=False):
        serializer = IncidentActionSerializer(data=request.data if body else request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        incidents = Incident.objects.filter(pk=incident_id, environment=scope["environment"])
        if scope["service"] != "*":
            incidents = incidents.filter(memberships__decision__service=scope["service"])
        incident = incidents.distinct().first()
        if incident is None:
            raise NotFound("incident_not_found")
        return incident


class IncidentDetailView(IncidentScopedView):
    def get(self, request, incident_id):
        incident = self.scoped_incident(request, incident_id)
        return Response({"schema_version": "incidents.v1", "incident": _incident_data(incident, detail=True)})


class IncidentStatusView(IncidentScopedView):
    def post(self, request, incident_id):
        serializer = IncidentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        incident = self.scoped_incident(request, incident_id, body=True)
        try:
            incident = transition_incident(incident, serializer.validated_data["status"], str(request.user.pk))
        except ValueError as error:
            raise ValidationError(str(error)) from error
        return Response({"schema_version": "incidents.v1", "incident": _incident_data(incident, detail=True)})


class IncidentAnalyzeView(IncidentScopedView):
    def post(self, request, incident_id):
        incident = self.scoped_incident(request, incident_id, body=True)
        if not build_incident_context(incident)["evidence_ids"]:
            raise ValidationError("incident_evidence_unavailable")
        analysis = IncidentAnalysis.objects.create(incident=incident, requested_by=request.user)
        from .tasks import analyze_incident_root_cause
        transaction.on_commit(lambda: analyze_incident_root_cause.delay(str(analysis.pk)))
        return Response({"schema_version": "incident-analysis.v1", "analysis_id": str(analysis.pk), "status": "pending"}, status=status.HTTP_202_ACCEPTED)


class TelemetryServiceListView(APIView):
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


class TelemetryQualityView(APIView):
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


class SystemOverviewView(APIView):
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
                else "degraded" if (error_rate or current_fault or anomaly) else "healthy"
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
        return Response({"schema_version": "overview.v3", "environment": environment, "services": summary, "healthy_service_count": sum(item["status"] == "healthy" for item in summary), "degraded_service_count": sum(item["status"] == "degraded" for item in summary), "unknown_service_count": sum(item["status"] == "unknown" for item in summary), "slowest_service": slowest, "busiest_queue": busiest, "open_incidents": Incident.objects.filter(environment=environment, status__in=(Incident.Status.OPEN, Incident.Status.INVESTIGATING)).count(), "highest_anomaly_score": ({"service": anomaly.service, "score": _normalized_decision_score(anomaly), "raw_score": anomaly.score, "severity": anomaly.severity} if anomaly else None), "active_fault_count": len(active_faults), "recovering_fault_count": len(recovering_faults), "active_faults": [_experiment_data(item) for item in active_faults], "recovering_faults": [_experiment_data(item) for item in recovering_faults], "fault_context_available": bool(current_fault or latest_completed_fault), "latest_fault": (_experiment_data(current_fault) if current_fault else None), "latest_completed_fault": (_experiment_data(latest_completed_fault) if latest_completed_fault else None), "dependencies": [["orders-api", "payments-api"], ["payments-api", "inventory-api"], ["inventory-api", "notifications-api"], ["notifications-api", "reporting-worker"]]})


class TelemetrySeriesView(APIView):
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


class TelemetryAggregateListView(APIView):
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


class AnomalyListView(APIView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        queryset = DetectionDecision.objects.filter(
            environment=scope["environment"], service=scope["service"], is_anomaly=True,
            feature__window_start__gte=scope["start"], feature__window_start__lt=scope["end"],
        ).select_related("feature").order_by("-feature__window_start", "detector_type")[:scope["limit"]]
        return Response({"schema_version": "anomalies.v1", "scope": {key: scope[key] for key in ("environment", "service", "start", "end")}, "results": [_decision_data(item) for item in queryset]})


class AnomalyDetailView(APIView):
    permission_classes = [IsSuperUser]

    def get(self, request, anomaly_id):
        serializer = LocalEnvironmentSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        try:
            decision = DetectionDecision.objects.select_related("feature").get(pk=anomaly_id, environment=serializer.validated_data["environment"], is_anomaly=True)
        except DetectionDecision.DoesNotExist as error:
            raise NotFound("anomaly_not_found") from error
        return Response({"schema_version": "anomalies.v1", "anomaly": _decision_data(decision, detail=True)})


class ModelListView(APIView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        models = DetectorModel.objects.filter(environment=scope["environment"], service=scope["service"])
        if not scope["all_time"]:
            models = models.filter(created_at__gte=scope["start"], created_at__lt=scope["end"])
        models = models.order_by("-created_at")[:scope["limit"]]
        return Response({"schema_version": "models.v1", "results": [_model_data(model) for model in models]})


class ModelReadinessView(APIView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        start = scope["start"]
        end = scope["end"]
        if scope["all_time"]:
            first_feature = TelemetryFeature.objects.filter(
                schema_version="features.v2",
                environment=scope["environment"],
                service=scope["service"],
            ).order_by("window_start").first()
            if first_feature is not None:
                start = first_feature.window_start
                end = timezone.now()
        return Response(model_data_readiness(
            environment=scope["environment"],
            service=scope["service"],
            start=start,
            end=end,
        ))


class ModelTrainView(APIView):
    permission_classes = [IsSuperUser]

    def post(self, request):
        serializer = ModelTrainSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            model = train_isolation_forest(environment=data["environment"], service=data["service"], start=data["start"], end=data["end"], minimum_samples=data["minimum_samples"], contamination=data["contamination"], random_state=data["random_state"])
        except ValueError as error:
            if str(error) == "model_training_insufficient_samples":
                raise AnalysisReadinessConflict(str(error)) from error
            raise ValidationError(str(error)) from error
        return Response({"schema_version": "models.v1", "model": _model_data(model)}, status=status.HTTP_201_CREATED)


class ModelActivateView(APIView):
    permission_classes = [IsSuperUser]

    def post(self, request, model_id):
        serializer = LocalEnvironmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            model = DetectorModel.objects.get(pk=model_id, environment=serializer.validated_data["environment"])
        except DetectorModel.DoesNotExist as error:
            raise NotFound("model_not_found") from error
        review = promotion_review(model)
        if not review["eligible"]:
            raise AnalysisReadinessConflict("model_promotion_evidence_insufficient")
        if review["already_active"]:
            return Response({"schema_version": "models.v1", "model": _model_data(model)})
        try:
            model = activate_model(model)
        except ValueError as error:
            raise ValidationError(str(error)) from error
        return Response({"schema_version": "models.v1", "model": _model_data(model)})


class ModelPromotionReviewView(APIView):
    permission_classes = [IsSuperUser]

    def get(self, request, model_id):
        serializer = LocalEnvironmentSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        try:
            model = DetectorModel.objects.get(pk=model_id, environment=serializer.validated_data["environment"])
        except DetectorModel.DoesNotExist as error:
            raise NotFound("model_not_found") from error
        return Response(promotion_review(model))


class LstmPrototypeTrainView(APIView):
    """Run the gated offline prototype explicitly; it never activates a live model."""

    permission_classes = [IsSuperUser]

    def post(self, request):
        serializer = LstmPrototypeTrainSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            materialized = materialize_sequence_journals(
                environment=data["environment"], service=data["service"],
                sequence_length=data["sequence_length"], start=data["start"], end=data["end"],
            )
            result = train_lstm_prototype(
                environment=data["environment"], service=data["service"],
                minimum_sequences=data["minimum_sequences"], epochs=data["epochs"], seed=data["seed"],
                start=data["start"], end=data["end"],
            )
        except ValueError as error:
            if str(error) in {"lstm_minimum_sequences_not_met", "lstm_split_incomplete"}:
                raise AnalysisReadinessConflict(str(error)) from error
            raise ValidationError(str(error)) from error
        return Response({
            "schema_version": "lstm-prototype-result.v1",
            "environment": data["environment"], "service": data["service"],
            "materialized_sequence_count": materialized,
            "sequence_length": data["sequence_length"], "epochs": data["epochs"], "seed": data["seed"],
            "train_samples": result.train_samples, "validation_samples": result.validation_samples,
            "test_samples": result.test_samples, "validation_accuracy": result.validation_accuracy,
            "test_accuracy": result.test_accuracy, "activated": False,
        })


class FaultExperimentListCreateView(APIView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        complete_expired_recoveries(environment=scope["environment"], service=scope["service"])
        experiments = FaultExperiment.objects.filter(environment=scope["environment"], service=scope["service"], created_at__gte=scope["start"], created_at__lt=scope["end"]).select_related("created_by", "repeated_from").order_by("-created_at")[:scope["limit"]]
        return Response({"schema_version": "fault-experiments.v1", "results": [_experiment_data(item) for item in experiments]})

    def post(self, request):
        serializer = FaultExperimentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            experiment = start_experiment(actor=request.user, service=data["service"], fault_type=data["fault_type"], duration_seconds=data["duration_seconds"], parameters=data["parameters"], seed=data["seed"])
        except PermissionError as error:
            raise PermissionDenied(str(error)) from error
        except ValueError as error:
            raise ValidationError(str(error)) from error
        return Response({"schema_version": "fault-experiments.v1", "experiment": _experiment_data(experiment)}, status=status.HTTP_201_CREATED)


class FaultExperimentActionView(APIView):
    permission_classes = [IsSuperUser]
    action = ""

    def post(self, request, experiment_id):
        serializer = LocalEnvironmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            experiment = FaultExperiment.objects.get(pk=experiment_id, environment=serializer.validated_data["environment"])
        except FaultExperiment.DoesNotExist as error:
            raise NotFound("fault_experiment_not_found") from error
        try:
            result = stop_experiment(experiment) if self.action == "stop" else repeat_experiment(experiment, actor=request.user)
        except (ValueError, RuntimeError) as error:
            raise ValidationError(str(error)) from error
        return Response({"schema_version": "fault-experiments.v1", "experiment": _experiment_data(result)})


class FaultExperimentStopView(FaultExperimentActionView):
    action = "stop"


class FaultExperimentRepeatView(FaultExperimentActionView):
    action = "repeat"


class EvaluationListView(APIView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        evaluations = DetectorEvaluation.objects.filter(experiment__environment=scope["environment"], experiment__service=scope["service"])
        if not scope["all_time"]:
            evaluations = evaluations.filter(evaluated_at__gte=scope["start"], evaluated_at__lt=scope["end"])
        evaluations = evaluations.select_related("experiment").order_by("-evaluated_at")[:scope["limit"]]
        results = [{"id": str(item.pk), "experiment_id": str(item.experiment_id), "detector_type": item.detector_type, "detector_version": item.detector_version, "configuration_version": item.configuration_version, "model_version": item.model_version or None, "confusion": {"true_positive": item.true_positive, "false_positive": item.false_positive, "true_negative": item.true_negative, "false_negative": item.false_negative}, "precision": item.precision, "recall": item.recall, "f1_score": item.f1_score, "false_positive_rate": item.false_positive_rate, "detection_delay_seconds": item.detection_delay_seconds, "recovery_delay_seconds": item.recovery_delay_seconds, "evaluated_at": item.evaluated_at} for item in evaluations]
        return Response({"schema_version": "evaluations.v1", "results": results})
