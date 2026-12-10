from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.models import DetectionDecision, TelemetryAggregate, TelemetryFeature
from sentinel.tests.helpers import bearer_token, create_superuser

SERIES_URL = "/api/telemetry/v1/series/"


class TelemetrySeriesTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.user = create_superuser()
        self.start = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)

    def aggregate(self, service, minute, *, count=1, average=1.0, p95=1.0, instance="1", fingerprint="a", metric="http.server.request_count", environment="local"):
        TelemetryAggregate.objects.create(
            window_start=self.start + timedelta(minutes=minute), environment=environment, service=service,
            instance=f"{service}-{instance}", deployment_id="demo", metric_name=metric, unit="count",
            dimensions_fingerprint=fingerprint, event_count=count, minimum=average, maximum=average,
            average=average, last_value=average, p50=average, p95=p95, p99=p95,
        )

    def get(self, **params):
        query = {"environment": "local", "start": self.start.isoformat(), "end": (self.start + timedelta(minutes=10)).isoformat(), "bucket": "1m"}
        query.update(params)
        return self.client.get(SERIES_URL, query, HTTP_AUTHORIZATION=bearer_token(self.user))

    def test_instances_and_dimensions_fold_into_one_point_per_bucket(self) -> None:
        self.aggregate("orders-api", 0, count=2, average=10.0, p95=12.0, instance="1", fingerprint="a")
        self.aggregate("orders-api", 0, count=6, average=20.0, p95=30.0, instance="2", fingerprint="b")
        self.aggregate("orders-api", 1, count=4, average=5.0, p95=6.0)

        response = self.get()

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["schema_version"], "telemetry-series.v1")
        series = body["series"][0]
        self.assertEqual(series["service"], "orders-api")
        self.assertEqual(len(series["points"]), 2)
        first = series["points"][0]
        self.assertEqual(first["count"], 8)
        self.assertAlmostEqual(first["average"], 17.5)
        self.assertEqual(first["p95"], 30.0)
        self.assertEqual(len(series["missing_buckets"]), 8)
        text = response.content.decode()
        self.assertNotIn("fingerprint", text)
        self.assertNotIn("orders-api-2", text)

    def test_larger_buckets_merge_minutes(self) -> None:
        for minute in range(5):
            self.aggregate("orders-api", minute, count=1)
        body = self.get(bucket="5m").json()
        points = body["series"][0]["points"]
        self.assertEqual(len(points), 1)
        self.assertEqual(points[0]["count"], 5)
        self.assertEqual(len(body["series"][0]["missing_buckets"]), 1)

    def test_service_without_data_in_range_is_listed_with_only_missing_buckets(self) -> None:
        self.aggregate("orders-api", 0)
        self.aggregate("payments-api", -120)
        body = self.get().json()
        payments = next(item for item in body["series"] if item["service"] == "payments-api")
        self.assertEqual(payments["points"], [])
        self.assertEqual(len(payments["missing_buckets"]), 10)

    def test_scope_filters_environment_service_and_metric(self) -> None:
        self.aggregate("orders-api", 0, count=3)
        self.aggregate("orders-api", 0, count=9, metric="http.server.error_rate")
        self.aggregate("payments-api", 0, count=4)
        body = self.get(service="orders-api").json()
        self.assertEqual([item["service"] for item in body["series"]], ["orders-api"])
        self.assertEqual(body["series"][0]["points"][0]["count"], 3)

    def test_unknown_service_is_not_found(self) -> None:
        self.aggregate("orders-api", 0)
        self.assertEqual(self.get(service="missing-api").status_code, 404)

    def test_malformed_and_unbounded_ranges_fail_closed(self) -> None:
        end = self.start + timedelta(minutes=10)
        self.assertEqual(self.get(start=end.isoformat(), end=self.start.isoformat()).status_code, 400)
        self.assertEqual(self.get(end=(self.start + timedelta(hours=25)).isoformat(), bucket="15m").status_code, 400)
        self.assertEqual(self.get(end=(self.start + timedelta(hours=10)).isoformat(), bucket="1m").status_code, 400)
        self.assertEqual(self.get(bucket="2m").status_code, 400)
        self.assertEqual(self.get(environment="production").status_code, 400)
        self.assertEqual(self.get(start="2026-12-01T10:00:00").status_code, 400)

    def test_deviations_reference_anomalous_decisions_in_their_bucket(self) -> None:
        self.aggregate("orders-api", 3)
        feature = TelemetryFeature.objects.create(
            schema_version="features.v2", environment="local", service="orders-api",
            window_start=self.start + timedelta(minutes=3), source_window_count=5,
        )
        anomalous = DetectionDecision.objects.create(
            feature=feature, environment="local", service="orders-api", detector_type="isolation_forest",
            detector_version="1.0.0", configuration_version="test.v1", is_anomaly=True, severity="warning", score=0.9,
        )
        DetectionDecision.objects.create(
            feature=feature, environment="local", service="orders-api", detector_type="zscore",
            detector_version="1.0.0", configuration_version="test.v1", is_anomaly=False, score=0.1,
        )
        deviations = self.get().json()["deviations"]
        self.assertEqual(len(deviations), 1)
        self.assertEqual(deviations[0]["service"], "orders-api")
        self.assertEqual(deviations[0]["decision_ids"], [str(anomalous.pk)])

    def test_requires_dashboard_access(self) -> None:
        self.assertEqual(self.client.get(SERIES_URL, {"environment": "local"}).status_code, 401)
        ordinary = get_user_model().objects.create_user(username="series-user", password="unused")
        response = self.client.get(SERIES_URL, {"environment": "local"}, HTTP_AUTHORIZATION=bearer_token(ordinary))
        self.assertEqual(response.status_code, 403)
