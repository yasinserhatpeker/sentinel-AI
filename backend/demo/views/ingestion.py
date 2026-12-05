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

from ..machine_authentication import DemoTelemetryTokenAuthentication, OtlpIngestKeyAuthentication
from ..access import IsDeveloperOrMachine, IsOtlpCollector
from .. import otlp_ingestion
from ..incident_analysis import persist_technical_evidence
from ..serializers import (
    TelemetryBatchSerializer,
    TechnicalEvidenceBatchSerializer,
)
from ..telemetry_pipeline import aggregate_minute, persist_metric_events

logger = logging.getLogger(__name__)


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
