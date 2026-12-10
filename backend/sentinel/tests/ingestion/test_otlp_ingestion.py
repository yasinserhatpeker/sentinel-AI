import gzip
import tempfile
from datetime import UTC, datetime, timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
    ExportMetricsServiceRequest,
    ExportMetricsServiceResponse,
)
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
    ExportTraceServiceResponse,
)
from opentelemetry.proto.common.v1.common_pb2 import AnyValue, KeyValue
from opentelemetry.proto.trace.v1.trace_pb2 import Span, Status
from rest_framework.test import APIClient

from sentinel.detection.isolation_forest import activate_model, score_with_active_model, train_isolation_forest
from sentinel.models import TechnicalEvidence, TelemetryEvent, TelemetryFeature
from sentinel.telemetry_pipeline import FEATURE_V2_NAMES
from sentinel.tests.helpers import bearer_token, create_superuser

# Test-only value; real keys come from the environment.
TEST_KEY = "test-otlp-ingest-key-0123456789abcdef"
TRACES = "/api/otlp/v1/traces"
METRICS = "/api/otlp/v1/metrics"


def attribute(key, value):
    if isinstance(value, bool):
        any_value = AnyValue(bool_value=value)
    elif isinstance(value, int):
        any_value = AnyValue(int_value=value)
    elif isinstance(value, float):
        any_value = AnyValue(double_value=value)
    else:
        any_value = AnyValue(string_value=value)
    return KeyValue(key=key, value=any_value)


def resource_attributes(service="notifications-api", environment="local", **extra):
    values = {"service.name": service, "deployment.environment.name": environment,
              "service.instance.id": "notifications-1", "service.version": "demo-2", **extra}
    return [attribute(key, value) for key, value in values.items() if value is not None]


@override_settings(OTLP_INGEST_KEY=TEST_KEY, CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class OtlpIngestionTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()
        self.end = timezone.now().replace(microsecond=0) - timedelta(seconds=5)
        self.span_counter = 0

    def span(self, *, kind=Span.SPAN_KIND_SERVER, duration_ms=120.0, status_code=200, attributes=(), error=False):
        self.span_counter += 1
        end_ns = int(self.end.timestamp() * 1e9)
        span = Span(
            trace_id=bytes.fromhex("0af7651916cd43dd8448eb211c80319c"),
            span_id=self.span_counter.to_bytes(8, "big"),
            name="request", kind=kind,
            start_time_unix_nano=end_ns - int(duration_ms * 1e6), end_time_unix_nano=end_ns,
        )
        if kind == Span.SPAN_KIND_SERVER:
            span.attributes.extend([
                attribute("http.route", "/v1/notifications/{id}/"),
                attribute("http.request.method", "POST"),
                attribute("http.response.status_code", status_code),
                attribute("url.full", "http://notifications/v1/notifications/42/?email=person@example.test"),
                attribute("user.id", "person-42"),
            ])
        span.attributes.extend(attributes)
        if error:
            span.status.code = Status.STATUS_CODE_ERROR
        return span

    def trace_request(self, spans, **resource):
        request = ExportTraceServiceRequest()
        resource_spans = request.resource_spans.add()
        resource_spans.resource.attributes.extend(resource_attributes(**resource))
        resource_spans.scope_spans.add().spans.extend(spans)
        return request.SerializeToString()

    def metrics_request(self, values, *, name="container.cpu.utilization", service="notifications-api"):
        request = ExportMetricsServiceRequest()
        resource_metrics = request.resource_metrics.add()
        resource_metrics.resource.attributes.extend(resource_attributes(service=service, **{"service.instance.id": None, "container.name": "sentinel-ai-notifications-api-1"}))
        metric = resource_metrics.scope_metrics.add().metrics.add()
        metric.name = name
        for offset, value in enumerate(values):
            point = metric.gauge.data_points.add()
            point.time_unix_nano = int((self.end - timedelta(seconds=15 * offset)).timestamp() * 1e9)
            point.as_double = value
        return request.SerializeToString()

    def post(self, path, body, *, key=TEST_KEY, content_type="application/x-protobuf", **headers):
        if key is not None:
            headers["HTTP_AUTHORIZATION"] = f"Bearer {key}"
        return self.client.generic("POST", path, body, content_type=content_type, **headers)

    def test_server_span_becomes_request_metrics_and_evidence(self) -> None:
        response = self.post(TRACES, self.trace_request([self.span(status_code=503, duration_ms=250.0)]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/x-protobuf")
        parsed = ExportTraceServiceResponse.FromString(response.content)
        self.assertEqual(parsed.partial_success.rejected_spans, 0)
        events = {event.metric_name: event for event in TelemetryEvent.objects.all()}
        self.assertEqual(set(events), {"http.server.request_count", "http.server.error_rate", "http.server.duration"})
        self.assertEqual(events["http.server.request_count"].metric_value, 1.0)
        self.assertEqual(events["http.server.error_rate"].metric_value, 1.0)
        self.assertAlmostEqual(events["http.server.duration"].metric_value, 250.0)
        duration = events["http.server.duration"]
        self.assertEqual((duration.service, duration.environment, duration.instance, duration.deployment_id),
                         ("notifications-api", "local", "notifications-1", "demo-2"))
        self.assertEqual(duration.trace_id, "0af7651916cd43dd8448eb211c80319c")
        self.assertEqual(duration.dimensions, {"route": "v1.notifications..id", "status_class": "5xx", "method": "POST"})
        evidence = TechnicalEvidence.objects.get()
        self.assertEqual((evidence.kind, evidence.event_code, evidence.severity), ("span", "http.server", "error"))

    def test_error_status_without_http_code_counts_as_error(self) -> None:
        span = self.span(error=True)
        del span.attributes[:]
        self.post(TRACES, self.trace_request([span]))
        self.assertEqual(TelemetryEvent.objects.get(metric_name="http.server.error_rate").metric_value, 1.0)

    def test_database_client_span_becomes_query_duration(self) -> None:
        span = self.span(kind=Span.SPAN_KIND_CLIENT, duration_ms=35.0, attributes=[
            attribute("db.system.name", "postgresql"), attribute("db.query.text", "SELECT * FROM people WHERE email = 'x'"),
        ])
        other_client = self.span(kind=Span.SPAN_KIND_CLIENT, attributes=[attribute("http.request.method", "GET")])
        internal = self.span(kind=Span.SPAN_KIND_INTERNAL)
        self.post(TRACES, self.trace_request([span, other_client, internal]))

        names = sorted(TelemetryEvent.objects.values_list("metric_name", flat=True))
        self.assertEqual(names, ["db.connection.usage", "db.query.duration"])
        self.assertAlmostEqual(TelemetryEvent.objects.get(metric_name="db.query.duration").metric_value, 35.0)

    def test_container_metrics_map_to_service_cpu_and_memory(self) -> None:
        self.post(METRICS, self.metrics_request([12.5, 14.0]))
        memory = self.metrics_request([256 * 1024 * 1024], name="container.memory.usage.total")
        response = self.post(METRICS, memory)

        self.assertEqual(response.status_code, 200)
        cpu = TelemetryEvent.objects.filter(metric_name="runtime.cpu.usage").order_by("observed_at")
        self.assertEqual([row.metric_value for row in cpu], [14.0, 12.5])
        self.assertEqual({(row.service, row.instance, row.unit) for row in cpu},
                         {("notifications-api", "sentinel-ai-notifications-api-1", "percent")})
        memory_row = TelemetryEvent.objects.get(metric_name="runtime.memory.usage")
        self.assertAlmostEqual(memory_row.metric_value, 256.0)
        self.assertEqual(memory_row.unit, "mb")

    def test_metrics_outside_the_allowlist_are_rejected_not_stored(self) -> None:
        response = self.post(METRICS, self.metrics_request([1.0, 2.0], name="process.cpu.utilization"))

        self.assertEqual(response.status_code, 200)
        parsed = ExportMetricsServiceResponse.FromString(response.content)
        self.assertEqual(parsed.partial_success.rejected_data_points, 2)
        self.assertEqual(parsed.partial_success.error_message, "metric_not_allowed")
        self.assertFalse(TelemetryEvent.objects.exists())

    def test_resending_the_same_batch_creates_no_duplicates(self) -> None:
        body = self.trace_request([self.span()])
        self.post(TRACES, body)
        self.post(TRACES, body)
        metrics = self.metrics_request([10.0])
        self.post(METRICS, metrics)
        self.post(METRICS, metrics)

        self.assertEqual(TelemetryEvent.objects.count(), 4)
        self.assertEqual(TechnicalEvidence.objects.count(), 1)

    def test_missing_or_wrong_key_is_rejected(self) -> None:
        body = self.trace_request([self.span()])
        missing = self.post(TRACES, body, key=None)
        wrong = self.post(TRACES, body, key="not-the-key-0123456789abcdefghijkl")
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(missing["WWW-Authenticate"], "Bearer")
        self.assertEqual(wrong.status_code, 401)
        self.assertFalse(TelemetryEvent.objects.exists())

    def test_dashboard_jwt_is_not_accepted(self) -> None:
        user = create_superuser()
        response = self.client.generic("POST", TRACES, self.trace_request([self.span()]),
                                       content_type="application/x-protobuf", HTTP_AUTHORIZATION=bearer_token(user))
        self.assertEqual(response.status_code, 401)

    def test_endpoint_is_disabled_without_a_configured_key(self) -> None:
        for configured in ("", "too-short"):
            with self.subTest(configured=configured), override_settings(OTLP_INGEST_KEY=configured):
                response = self.post(TRACES, self.trace_request([self.span()]), key=configured or "x")
                self.assertEqual(response.status_code, 503)
        self.assertFalse(TelemetryEvent.objects.exists())

    def test_malformed_or_unsupported_requests_write_nothing(self) -> None:
        cases = {
            "protobuf": (b"\xff\xff\xff\xff", "application/x-protobuf", 400),
            "json": (b"{}", "application/json", 415),
        }
        for name, (body, content_type, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.post(TRACES, body, content_type=content_type).status_code, expected)
        oversized = b"\x00" * (1024 * 1024 + 1)
        self.assertEqual(self.post(TRACES, oversized).status_code, 413)
        bomb = gzip.compress(b"\x00" * (2 * 1024 * 1024))
        self.assertEqual(self.post(TRACES, bomb, HTTP_CONTENT_ENCODING="gzip").status_code, 413)
        self.assertFalse(TelemetryEvent.objects.exists())

    def test_gzip_body_is_accepted(self) -> None:
        body = gzip.compress(self.trace_request([self.span()]))
        self.assertEqual(self.post(TRACES, body, HTTP_CONTENT_ENCODING="gzip").status_code, 200)
        self.assertEqual(TelemetryEvent.objects.count(), 3)

    def test_too_many_spans_rejects_the_whole_request(self) -> None:
        spans = [self.span() for _ in range(2001)]
        self.assertEqual(self.post(TRACES, self.trace_request(spans)).status_code, 413)
        self.assertFalse(TelemetryEvent.objects.exists())

    def test_invalid_resources_are_reported_as_partial_success(self) -> None:
        request = ExportTraceServiceRequest()
        for service, environment in (("notifications-api", "local"), ("Bad Service", "local"), ("orders-api", "production")):
            resource_spans = request.resource_spans.add()
            resource_spans.resource.attributes.extend(resource_attributes(service=service, environment=environment))
            resource_spans.scope_spans.add().spans.extend([self.span()])
        response = self.post(TRACES, request.SerializeToString())

        parsed = ExportTraceServiceResponse.FromString(response.content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(parsed.partial_success.rejected_spans, 2)
        self.assertEqual(parsed.partial_success.error_message, "environment_not_allowed,service_invalid")
        self.assertEqual(set(TelemetryEvent.objects.values_list("service", flat=True)), {"notifications-api"})

    def test_attributes_outside_the_allowlist_never_reach_storage_or_logs(self) -> None:
        span = self.span(attributes=[attribute("db.statement", "SELECT secret")])
        with self.assertLogs("sentinel.views", level="INFO") as logs:
            self.post(TRACES, self.trace_request([span]))
        stored = " ".join(
            f"{row.dimensions} {row.instance} {row.deployment_id} {row.trace_id}" for row in TelemetryEvent.objects.all()
        )
        for value in ("person@example.test", "person-42", "SELECT secret", "/v1/notifications/42"):
            self.assertNotIn(value, stored)
            self.assertNotIn(value, "\n".join(logs.output))
        self.assertIn("accepted=3", "\n".join(logs.output))


class MissingDatabaseInputDetectionTests(TestCase):
    """A service with spans and container metrics only (no database spans) is still scored."""

    start = datetime(2026, 11, 1, tzinfo=UTC)

    def feature(self, index: int, *, latency: float, error_rate: float = 0.01) -> TelemetryFeature:
        context = {name: None for name in FEATURE_V2_NAMES}
        context["rolling_15m.latency_p95_ms.mean"] = latency
        return TelemetryFeature.objects.create(
            schema_version="features.v2", window_start=self.start + timedelta(minutes=index * 5),
            environment="local", service="edge-api", source_window_count=5,
            request_count=100.0 + (index % 5), error_rate=error_rate, latency_p95_ms=latency,
            cpu_average=20.0 + (index % 4), memory_average_mb=128.0 + (index % 3),
            db_query_p95_ms=None, queue_depth_max=None, queue_oldest_age_max_seconds=None,
            queue_enqueue_count=None, queue_dequeue_count=None, failed_task_count=None,
            feature_values=context,
        )

    def test_absent_database_feature_is_not_used_and_does_not_raise(self) -> None:
        for index in range(60):
            self.feature(index, latency=100.0 + (index % 7))
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="edge-api", start=self.start,
                end=self.start + timedelta(hours=5), minimum_samples=50, contamination=0.05, random_state=7,
            )
            self.assertNotIn("db_query_p95_ms", model.feature_names)
            activate_model(model)
            normal = score_with_active_model(self.feature(60, latency=103.0))
            outlier = score_with_active_model(self.feature(61, latency=5000.0, error_rate=0.8))

        self.assertIsNotNone(normal)
        self.assertFalse(normal.is_anomaly)
        self.assertTrue(outlier.is_anomaly)
