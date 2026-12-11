"""Customer data boundary (spec demo-services-decoupling).

SentinelAI never receives customer code and stores only reduced telemetry. These tests send
everything an instrumented application could leak and look for it in every stored row.
"""

from datetime import timedelta
from uuid import uuid4

from django.apps import apps
from django.core.cache import cache
from django.forms.models import model_to_dict
from django.test import TestCase, override_settings
from django.urls import get_resolver
from django.utils import timezone
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from opentelemetry.proto.trace.v1.trace_pb2 import Span
from rest_framework.parsers import FileUploadParser, FormParser, MultiPartParser
from rest_framework.test import APIClient

from sentinel.models import TelemetryEvent
from sentinel.tests.helpers import bearer_token, create_superuser
from sentinel.tests.ingestion.test_otlp_ingestion import TEST_KEY, TRACES, attribute, resource_attributes

# Values an application could leak through OpenTelemetry. None may be stored anywhere.
LEAKS = {
    "code.filepath": "/srv/app/billing/secret_module.py",
    "code.function": "charge_customer_card",
    "code.lineno": 4242,
    "exception.message": "card 4111111111111111 declined for jane@example.test",
    "exception.stacktrace": "Traceback (most recent call last): File billing/secret_module.py",
    "db.statement": "SELECT * FROM cards WHERE owner = 'jane'",
    "db.query.text": "UPDATE accounts SET balance = 0",
    "url.full": "https://shop.example.test/checkout?token=leaked-token-123",
    "url.query": "token=leaked-token-123",
    "http.request.header.authorization": "Bearer leaked-bearer-456",
    "http.request.body": "{\"password\": \"leaked-password-789\"}",
    "user.email": "jane@example.test",
    "user.id": "customer-31337",
    "enduser.id": "customer-31337",
    "client.address": "203.0.113.77",
    "process.command_line": "python manage.py runserver --secret leaked-arg",
}
NEEDLES = ("secret_module", "charge_customer_card", "4111111111111111", "jane", "Traceback", "SELECT", "UPDATE",
           "leaked", "customer-31337", "203.0.113.77", "example.test")


def stored_text() -> str:
    """Every field of every row of every SentinelAI model, as one string."""

    rows = []
    for model in apps.get_app_config("sentinel").get_models():
        for instance in model.objects.all():
            rows.append(repr(model_to_dict(instance)))
    return "\n".join(rows)


@override_settings(OTLP_INGEST_KEY=TEST_KEY, CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class OtlpBoundaryTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()

    def post_span(self, extra_attributes, *, method="POST", route="/checkout/{order_id}/", events=True):
        end = timezone.now().replace(microsecond=0) - timedelta(seconds=5)
        end_ns = int(end.timestamp() * 1e9)
        span = Span(trace_id=bytes.fromhex("0af7651916cd43dd8448eb211c80319c"), span_id=(7).to_bytes(8, "big"),
                    name="POST /checkout/jane@example.test", kind=Span.SPAN_KIND_SERVER,
                    start_time_unix_nano=end_ns - 120_000_000, end_time_unix_nano=end_ns)
        span.attributes.extend([attribute("http.route", route), attribute("http.request.method", method),
                                attribute("http.response.status_code", 500)])
        span.attributes.extend(attribute(key, value) for key, value in extra_attributes.items())
        if events:
            event = span.events.add()
            event.name = "exception"
            event.time_unix_nano = end_ns
            event.attributes.extend(attribute(key, value) for key, value in LEAKS.items() if key.startswith("exception."))
        request = ExportTraceServiceRequest()
        resource_spans = request.resource_spans.add()
        resource_spans.resource.attributes.extend(resource_attributes(
            service="checkout-api", **{"process.command_line": LEAKS["process.command_line"], "code.filepath": LEAKS["code.filepath"]}))
        resource_spans.scope_spans.add().spans.append(span)
        return self.client.generic("POST", TRACES, request.SerializeToString(), content_type="application/x-protobuf",
                                   HTTP_AUTHORIZATION=f"Bearer {TEST_KEY}")

    def test_code_errors_queries_urls_headers_and_people_are_never_stored(self) -> None:
        response = self.post_span(LEAKS)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(TelemetryEvent.objects.exists())
        stored = stored_text()
        for needle in NEEDLES:
            self.assertNotIn(needle, stored)

    def test_stored_measurement_labels_are_only_the_allow_list(self) -> None:
        self.post_span(LEAKS, method="PURGE")

        keys = {key for row in TelemetryEvent.objects.all() for key in row.dimensions}
        self.assertLessEqual(keys, {"route", "method", "status_class"})
        methods = {row.dimensions.get("method") for row in TelemetryEvent.objects.all()} - {None}
        self.assertEqual(methods, {"_OTHER"})


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class DirectIngestionDimensionTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()
        self.user = create_superuser()

    def post(self, dimensions):
        event = {
            "event_id": str(uuid4()), "observed_at": timezone.now().isoformat(),
            "metric": {"name": "http.server.duration", "value": 120.0, "unit": "ms"},
            "context": {"environment": "local", "service": "checkout-api", "instance": "api-1"},
            "dimensions": dimensions,
        }
        return self.client.post("/api/telemetry/v1/", {"schema_version": "telemetry.v1", "events": [event]},
                                format="json", HTTP_AUTHORIZATION=bearer_token(self.user))

    def test_allow_listed_labels_are_accepted(self) -> None:
        response = self.post({"route": "checkout.create", "method": "POST", "status_class": "2xx",
                              "queue": "payments", "outcome": "completed", "correlation_id": str(uuid4())})

        self.assertEqual(response.status_code, 202)

    def test_any_other_label_rejects_the_batch_and_stores_nothing(self) -> None:
        for dimensions in ({"user_id": "customer-31337"}, {"email": "jane"}, {"tenant": "acme"}, {"file": "billing.py"}):
            with self.subTest(dimensions=dimensions):
                response = self.post(dimensions)
                self.assertEqual(response.status_code, 400)
        self.assertFalse(TelemetryEvent.objects.exists())

    def test_allow_listed_labels_with_another_shape_are_rejected(self) -> None:
        for dimensions in ({"correlation_id": "customer-31337"}, {"status_class": "jane"}, {"method": "jane"},
                           {"outcome": "customer-31337"}, {"route": "checkout/jane@example.test"}, {"queue": "Payments Queue"}):
            with self.subTest(dimensions=dimensions):
                response = self.post(dimensions)
                self.assertEqual(response.status_code, 400)
        self.assertFalse(TelemetryEvent.objects.exists())


class NoUploadTests(TestCase):
    def test_no_endpoint_accepts_forms_or_files(self) -> None:
        def views(patterns):
            for pattern in patterns:
                if hasattr(pattern, "url_patterns"):
                    yield from views(pattern.url_patterns)
                else:
                    yield getattr(pattern.callback, "cls", None)

        forbidden = (MultiPartParser, FormParser, FileUploadParser)
        for view in filter(None, views(get_resolver().url_patterns)):
            with self.subTest(view=view.__name__):
                parsers = getattr(view, "parser_classes", ())
                self.assertFalse(any(issubclass(parser, forbidden) for parser in parsers))

    def test_a_multipart_upload_is_refused(self) -> None:
        client = APIClient()
        user = create_superuser()
        response = client.post("/api/telemetry/v1/", {"file": ("app.zip", b"PK\x03\x04")}, format="multipart",
                               HTTP_AUTHORIZATION=bearer_token(user))
        self.assertEqual(response.status_code, 415)
