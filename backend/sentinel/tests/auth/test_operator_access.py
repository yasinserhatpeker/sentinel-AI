from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.auth.permissions import OPERATOR_GROUP
from sentinel.models import TelemetryAggregate
from sentinel.tests.helpers import bearer_token, create_superuser


class OperatorAccessTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.developer = create_superuser()
        self.operator = get_user_model().objects.create_user(username="operator-access", password="unused")
        group, _ = Group.objects.get_or_create(name=OPERATOR_GROUP)
        self.operator.groups.add(group)
        self.ordinary = get_user_model().objects.create_user(username="ordinary-access", password="unused")
        end = timezone.now()
        self.scope = {"environment": "local", "service": "orders-api", "start": (end - timedelta(hours=1)).isoformat(), "end": end.isoformat()}
        TelemetryAggregate.objects.create(
            window_start=end - timedelta(minutes=1), environment="local", service="orders-api",
            instance="orders-api-1", deployment_id="test", metric_name="http.server.duration",
            unit="ms", dimensions_fingerprint="operator-access", event_count=1,
            minimum=100, maximum=100, average=100, last_value=100, p50=100, p95=100, p99=100,
        )

    def auth(self, user):
        return {"HTTP_AUTHORIZATION": bearer_token(user)}

    def test_operator_can_read_dashboard_but_unaffiliated_user_cannot(self):
        requests = (
            ("/api/telemetry/v1/services/", {"environment": "local"}),
            ("/api/telemetry/v1/overview/", {"environment": "local"}),
            ("/api/telemetry/v1/aggregates/", self.scope),
            ("/api/anomalies/v1/", self.scope),
            ("/api/incidents/v1/", {**self.scope, "service": "*"}),
        )
        for path, query in requests:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path, query, **self.auth(self.ordinary)).status_code, 403)
                self.assertEqual(self.client.get(path, query, **self.auth(self.operator)).status_code, 200)

    def test_operator_cannot_run_developer_or_ingestion_actions(self):
        writes = (
            ("/api/orders/", {}),
            ("/api/telemetry/v1/", {}),
            ("/api/technical-evidence/v1/", {}),
            ("/api/models/v1/train/", {}),
            ("/api/fault-experiments/v1/", {}),
        )
        for path, body in writes:
            with self.subTest(path=path):
                response = self.client.post(path, body, format="json", **self.auth(self.operator))
                self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get("/api/models/v1/", self.scope, **self.auth(self.operator)).status_code, 403)
        self.assertEqual(self.client.get("/api/evaluations/v1/", self.scope, **self.auth(self.operator)).status_code, 403)
        self.assertEqual(self.client.get("/api/telemetry/v1/quality/", {"environment": "local", "service": "orders-api"}, **self.auth(self.operator)).status_code, 403)

    def test_group_removal_revokes_existing_access_token(self):
        token = self.auth(self.operator)
        self.assertEqual(self.client.get("/api/telemetry/v1/services/", {"environment": "local"}, **token).status_code, 200)
        self.operator.groups.clear()
        self.assertEqual(self.client.get("/api/telemetry/v1/services/", {"environment": "local"}, **token).status_code, 403)
