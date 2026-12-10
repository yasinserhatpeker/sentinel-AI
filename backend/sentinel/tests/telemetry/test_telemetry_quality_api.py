from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.models import TelemetryEvent, TelemetryFeature
from sentinel.telemetry_pipeline import feature_window_start
from sentinel.tests.helpers import bearer_token, create_superuser


class TelemetryQualityApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = create_superuser()
        self.ordinary = get_user_model().objects.create_user(username="quality-user", password="unused")
        self.scope = {"environment": "local", "service": "orders-api", "range": "1h"}

    def test_quality_requires_superuser_and_explicit_local_scope(self):
        self.assertEqual(self.client.get("/api/telemetry/v1/quality/", self.scope).status_code, 401)
        self.assertEqual(self.client.get(
            "/api/telemetry/v1/quality/", self.scope,
            HTTP_AUTHORIZATION=bearer_token(self.ordinary),
        ).status_code, 403)
        self.assertEqual(self.client.get(
            "/api/telemetry/v1/quality/", {"environment": "local"},
            HTTP_AUTHORIZATION=bearer_token(self.admin),
        ).status_code, 400)
        self.assertEqual(self.client.get(
            "/api/telemetry/v1/quality/", {**self.scope, "environment": "production"},
            HTTP_AUTHORIZATION=bearer_token(self.admin),
        ).status_code, 400)

    def test_quality_reports_complete_support_and_missing_metrics(self):
        now = timezone.now()
        window = feature_window_start(now) - timedelta(minutes=10)
        TelemetryEvent.objects.create(
            event_id=uuid4(), schema_version="telemetry.v1", observed_at=now,
            environment="local", service="orders-api", instance="api-1",
            metric_name="http.server.duration", metric_value=40.0, unit="ms",
            dimensions={}, dimensions_fingerprint="quality-test",
        )
        TelemetryFeature.objects.create(
            schema_version="features.v2", environment="local", service="orders-api",
            window_start=window, source_window_count=5,
            request_count=20.0, latency_p95_ms=40.0,
        )
        response = self.client.get(
            "/api/telemetry/v1/quality/", self.scope,
            HTTP_AUTHORIZATION=bearer_token(self.admin),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["schema_version"], "quality.v1")
        self.assertEqual(response.data["status"], "healthy")
        self.assertEqual(response.data["complete_source_windows"], 1)
        self.assertEqual(response.data["materialized_windows"], 1)
        self.assertEqual(response.data["expected_windows"], 12)
        self.assertEqual(response.data["missing_windows"], 11)
        self.assertEqual(response.data["missing_metric_counts"]["request_count"], 0)
        self.assertEqual(response.data["missing_metric_counts"]["error_rate"], 1)
