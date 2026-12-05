"""Telemetry ingestion endpoints: direct envelope, OTLP and technical evidence."""

import logging

from django.core.cache import cache
from django.http import HttpResponse
from google.rpc import status_pb2
from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from ..machine_authentication import (
    DemoTelemetryTokenAuthentication,
    OtlpIngestKeyAuthentication,
    WorkspaceIngestionKeyAuthentication,
)
from ..access import IsDeveloperOrMachine, IsOtlpCollector
from .. import otlp_ingestion
from ..incident_analysis import persist_deployments, persist_technical_evidence
from ..serializers import (
    DeploymentBatchSerializer,
    TelemetryBatchSerializer,
    TechnicalEvidenceBatchSerializer,
)
from ..quota import ServiceLimitReached, batch_services, register_services
from ..telemetry_pipeline import aggregate_minute, persist_metric_events
from ..workspace_scope import demo_workspace, use_workspace


def ingest_workspace(request):
    """The workspace comes from the authenticated key, never from the payload."""

    return getattr(request.user, "workspace", None) or demo_workspace()


def _aggregate_inline(workspace, windows) -> None:
    for window in windows:
        cache_key = f"telemetry:inline-aggregate:{workspace.pk}:{window.isoformat()}"
        if cache.add(cache_key, "1", timeout=1):
            aggregate_minute(window, wait_for_lock=False)


def _limit_response(error: ServiceLimitReached) -> Response:
    return Response(
        {"error": {"code": error.code}, "limit": error.limit},
        status=status.HTTP_403_FORBIDDEN,
    )

logger = logging.getLogger(__name__)


class TelemetryIngestView(APIView):
    # Browser users retain JWT access; local demo containers use a secret-derived signature.
    authentication_classes = [WorkspaceIngestionKeyAuthentication, DemoTelemetryTokenAuthentication, JWTAuthentication]
    permission_classes = [IsDeveloperOrMachine]

    def post(self, request):
        workspace = ingest_workspace(request)
        with use_workspace(workspace):
            serializer = TelemetryBatchSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            events = serializer.validated_data["events"]
            try:
                with transaction.atomic():
                    register_services(workspace, batch_services(events))
                    inserted, duplicates = persist_metric_events(events)
            except ServiceLimitReached as error:
                return _limit_response(error)
            # Keep the local dashboard responsive after a genuine service request.
            # Debounce concurrent service bursts and never make ingest requests wait
            # behind the same PostgreSQL advisory lock. Dashboard reads perform one
            # authoritative recomputation after the burst.
            _aggregate_inline(workspace, {event["observed_at"].replace(second=0, microsecond=0) for event in events})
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
        workspace = ingest_workspace(request)
        with use_workspace(workspace):
            return self._ingest(request, workspace)

    def _ingest(self, request, workspace):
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
        try:
            with transaction.atomic():
                register_services(workspace, batch_services(conversion.metric_events, conversion.evidence))
                events = conversion.metric_events
                for start in range(0, len(events), 100):
                    inserted, repeated = persist_metric_events(events[start:start + 100])
                    accepted += inserted
                    duplicates += repeated
                if conversion.evidence:
                    persist_technical_evidence(conversion.evidence)
        except ServiceLimitReached as error:
            # 403 is permanent for an OTLP exporter: the batch is dropped, not retried.
            logger.info("otlp_ingest_rejected signal=%s status=403 code=%s workspace=%s", self.signal, error.code, workspace.slug)
            return HttpResponse(
                status_pb2.Status(code=7, message=error.code).SerializeToString(),
                status=403, content_type=otlp_ingestion.OTLP_CONTENT_TYPE,
            )
        _aggregate_inline(workspace, {event["observed_at"].replace(second=0, microsecond=0) for event in conversion.metric_events})
        services = sorted({event["context"]["service"] for event in conversion.metric_events})[:10]
        logger.info(
            "otlp_ingest signal=%s workspace=%s accepted=%s duplicates=%s rejected=%s services=%s",
            self.signal, workspace.slug, accepted, duplicates, conversion.rejected, ",".join(services),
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
    authentication_classes = [WorkspaceIngestionKeyAuthentication, DemoTelemetryTokenAuthentication, JWTAuthentication]
    permission_classes = [IsDeveloperOrMachine]

    def post(self, request):
        workspace = ingest_workspace(request)
        with use_workspace(workspace):
            serializer = TechnicalEvidenceBatchSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            events = serializer.validated_data["events"]
            try:
                with transaction.atomic():
                    register_services(workspace, batch_services([], events))
                    accepted, duplicates = persist_technical_evidence(events)
            except ServiceLimitReached as error:
                return _limit_response(error)
        return Response({"schema_version": "technical-evidence.v1", "accepted": accepted, "duplicates": duplicates}, status=status.HTTP_202_ACCEPTED)


class DeploymentIngestView(APIView):
    """``deployment.v1``: one to ten service releases, stored in the caller's workspace."""

    authentication_classes = [WorkspaceIngestionKeyAuthentication, DemoTelemetryTokenAuthentication, JWTAuthentication]
    permission_classes = [IsDeveloperOrMachine]

    def post(self, request):
        workspace = ingest_workspace(request)
        with use_workspace(workspace):
            serializer = DeploymentBatchSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            events = serializer.validated_data["events"]
            try:
                with transaction.atomic():
                    register_services(workspace, batch_services([], events))
                    accepted, duplicates = persist_deployments(events)
            except ServiceLimitReached as error:
                return _limit_response(error)
        logger.info("deployments_ingested", extra={"workspace": workspace.slug, "accepted": accepted, "duplicates": duplicates})
        return Response({"schema_version": "deployment.v1", "accepted": accepted, "duplicates": duplicates}, status=status.HTTP_202_ACCEPTED)
