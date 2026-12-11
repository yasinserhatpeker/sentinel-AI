"""Declared fault targets and the signed control contract (spec demo-services-decoupling)."""

import hashlib
import hmac
import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from sentinel.faults.orchestration import _send_control
from sentinel.faults.targets import FaultTargetInvalid, replace_fault_targets, validate_targets
from sentinel.models import FaultTarget, Workspace
from sentinel.tests.helpers import DEMO_FAULT_TARGETS, bearer_token, create_superuser, seed_demo_fault_targets
from sentinel.workspaces.scope import demo_workspace

SECRET = "test-fault-control-secret-0123456789"


class FaultTargetRulesTests(TestCase):
    def test_rules(self):
        base = {"service": "web", "control_url": "http://web:8080", "fault_types": ["high_latency"]}
        cases = {
            "fault_target_url_not_local": {**base, "control_url": "https://shop.example.com"},
            "fault_target_url_invalid": {**base, "control_url": "ftp://web"},
            "fault_target_types_invalid": {**base, "fault_types": ["rm_rf"]},
            "fault_target_service_invalid": {**base, "service": "Web"},
            "fault_targets_invalid": {**base, "secret": "x"},
        }
        for code, entry in cases.items():
            with self.subTest(code=code), self.assertRaisesMessage(FaultTargetInvalid, code):
                validate_targets([entry])
        for url in ("http://localhost:9000", "http://127.0.0.1:8080", "http://10.0.0.5:8080", "http://host.docker.internal:8080"):
            validate_targets([{**base, "control_url": url}])

    @override_settings(FAULT_TARGET_ALLOW_REMOTE=True)
    def test_remote_targets_need_an_explicit_setting(self):
        validate_targets([{"service": "web", "control_url": "https://shop.example.com", "fault_types": ["high_latency"]}])

    def test_targets_exist_only_in_the_demo_project(self):
        other = Workspace.objects.create(name="Acme", slug="acme")
        with self.assertRaisesMessage(FaultTargetInvalid, "fault_targets_demo_only"):
            replace_fault_targets(other, DEMO_FAULT_TARGETS)
        self.assertEqual(replace_fault_targets(demo_workspace(), DEMO_FAULT_TARGETS), 5)
        self.assertEqual(FaultTarget.objects.count(), 5)


class ControlRequestTests(TestCase):
    def setUp(self):
        seed_demo_fault_targets()

    @override_settings(FAULT_CONTROL_SECRET=SECRET)
    @patch("sentinel.faults.orchestration.urllib.request.urlopen")
    def test_request_goes_to_the_declared_url_signed_with_the_environment_secret(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'{"status": "idle"}'

        self.assertEqual(_send_control("reporting-worker", {"action": "status"}), {"status": "idle"})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://reporting-worker:8080/_internal/fault-control/")
        timestamp = request.headers["X-fault-timestamp"]
        message = b"sentinelai-fault-control-v1." + timestamp.encode() + b"." + json.dumps({"action": "status"}).replace(" ", "").encode()
        self.assertEqual(request.headers["X-fault-signature"], hmac.new(SECRET.encode(), message, hashlib.sha256).hexdigest())

    @patch("sentinel.faults.orchestration.urllib.request.urlopen")
    def test_without_a_secret_or_target_nothing_is_sent(self, urlopen):
        with override_settings(FAULT_CONTROL_SECRET=""), self.assertRaisesMessage(RuntimeError, "fault_control_unavailable"):
            _send_control("orders-api", {"action": "status"})
        with override_settings(FAULT_CONTROL_SECRET=SECRET), self.assertRaisesMessage(RuntimeError, "fault_control_unavailable"):
            _send_control("unknown-api", {"action": "status"})
        urlopen.assert_not_called()


class FaultTargetApiTests(TestCase):
    def test_superuser_reads_the_demo_targets(self):
        seed_demo_fault_targets()
        response = APIClient().get("/api/fault-experiments/v1/targets/", HTTP_AUTHORIZATION=bearer_token(create_superuser()))

        self.assertEqual(response.status_code, 200)
        targets = {row["service"]: row["fault_types"] for row in response.data["targets"]}
        self.assertIn("queue_backlog", targets["reporting-worker"])
        self.assertNotIn("control_url", response.data["targets"][0])
