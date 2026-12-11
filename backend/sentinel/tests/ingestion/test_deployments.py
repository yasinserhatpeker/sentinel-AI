"""deployment.v1 ingest, workspace scope, retention and incident context."""

import json
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.incidents.analysis import build_incident_context, call_external_llm
from sentinel.incidents.correlation import correlate_window
from sentinel.auth.machine_auth import DemoTelemetryTokenAuthentication
from sentinel.models import DeploymentEvent, DetectionDecision, Incident, TelemetryFeature, Workspace, WorkspaceMembership
from sentinel.telemetry_pipeline.storage import purge_expired_events
from sentinel.tests.helpers import bearer_token, seed_demo_service_map
from sentinel.tests.workspaces.test_workspaces import LOCMEM, make_member
from sentinel.workspaces.scope import use_workspace

URL = "/api/deployments/v1/"


def release(service="orders-api", *, deployed_at=None, **fields):
    return {
        "event_id": str(uuid.uuid4()), "deployed_at": (deployed_at or timezone.now()).isoformat(),
        "environment": "local", "service": service, "deployment_id": "v1.4.2", **fields,
    }


def batch(*events):
    return {"schema_version": "deployment.v1", "events": list(events)}


@override_settings(CACHES=LOCMEM)
class DeploymentIngestTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def machine(self, body):
        return self.client.post(URL, body, format="json",
                                HTTP_X_TELEMETRY_SIGNATURE=DemoTelemetryTokenAuthentication.expected_signature())

    def test_demo_release_is_stored_once_and_repeats_are_duplicates(self):
        body = batch(release(commit="ABCDEF1", description="Ödeme\nsürümü  "))
        response = self.machine(body)
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json(), {"schema_version": "deployment.v1", "accepted": 1, "duplicates": 0})
        self.assertEqual(self.machine(body).json(), {"schema_version": "deployment.v1", "accepted": 0, "duplicates": 1})
        stored = DeploymentEvent.objects.get()
        self.assertEqual((stored.service, stored.deployment_id, stored.commit), ("orders-api", "v1.4.2", "abcdef1"))
        self.assertEqual(stored.description, "Ödeme sürümü")

    def test_malformed_releases_fail_closed(self):
        now = timezone.now()
        refused = (
            batch(release(deployed_at=now + timedelta(minutes=10))),
            batch(release(deployed_at=now - timedelta(days=30))),
            batch(release(author="someone")),
            batch(release(commit="not-a-hash")),
            batch(release(description="x" * 161)),
            batch(release(deployment_id="v1 with spaces")),
            batch(*(release() for _ in range(11))),
            {"schema_version": "deployment.v2", "events": [release()]},
            {**batch(release()), "extra": True},
        )
        for body in refused:
            with self.subTest(body=str(body)[:80]):
                self.assertEqual(self.machine(body).status_code, 400)
        same = release()
        self.assertEqual(self.machine(batch(same, same)).status_code, 400)
        self.assertEqual(self.client.post(URL, batch(release()), format="json").status_code, 401)
        self.assertFalse(DeploymentEvent.objects.exists())

    def test_workspace_key_writes_into_its_own_workspace_only(self):
        workspace = Workspace.objects.create(name="Acme", slug="acme")
        owner = make_member(workspace, "owner@acme.test")
        token = self.client.post("/api/workspaces/v1/keys/", {"label": "ci"}, format="json",
                                 HTTP_AUTHORIZATION=bearer_token(owner)).json()["token"]
        body = batch({**release("billing"), "environment": "production"})
        response = self.client.post(URL, body, format="json", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 202)
        self.assertFalse(DeploymentEvent.objects.exists(), "the demo scope sees none of it")
        with use_workspace(workspace):
            self.assertEqual(DeploymentEvent.objects.get().service, "billing")
        self.assertTrue(workspace.services.filter(service="billing").exists())

    def test_retention_removes_expired_releases(self):
        old = DeploymentEvent.objects.create(event_id=uuid.uuid4(), deployed_at=timezone.now() - timedelta(days=40),
                                             environment="local", service="orders-api", deployment_id="old")
        DeploymentEvent.objects.create(event_id=uuid.uuid4(), deployed_at=timezone.now(),
                                       environment="local", service="orders-api", deployment_id="new")
        purge_expired_events()
        self.assertEqual(list(DeploymentEvent.objects.values_list("deployment_id", flat=True)), ["new"])
        self.assertFalse(DeploymentEvent.objects.filter(pk=old.pk).exists())


class DeploymentContextTests(TestCase):
    def setUp(self):
        seed_demo_service_map()
        self.now = timezone.now().replace(second=0, microsecond=0) - timedelta(hours=2)

    def at(self, minute):
        return self.now + timedelta(minutes=minute)

    def open_incident(self, service="orders-api"):
        for minute in (0, 5):
            feature = TelemetryFeature.objects.create(
                schema_version="features.v2", environment="local", service=service, window_start=self.at(minute),
                source_window_count=5, latency_p95_ms=920, error_rate=0.21,
            )
            DetectionDecision.objects.create(
                feature=feature, environment="local", service=service, detector_type="median_mad",
                detector_version="1.0.0", configuration_version="test.v1", is_anomaly=True, severity="warning", score=0.9,
            )
        correlate_window(self.at(0))
        return Incident.objects.get()

    def deploy(self, service, minute, label="v2", environment="local", **fields):
        return DeploymentEvent.objects.create(event_id=uuid.uuid4(), deployed_at=self.at(minute), environment=environment,
                                              service=service, deployment_id=label, **fields)

    def test_context_lists_member_and_dependency_releases_inside_the_lookback(self):
        incident = self.open_incident()
        member = self.deploy("orders-api", -12, "v2.0.1")
        dependency = self.deploy("payments-api", -30, "v7")
        self.deploy("orders-api", -90)                 # before the 60-minute lookback
        during = self.deploy("orders-api", 7, "v2.0.2")  # inside the last anomalous window (5-10)
        self.deploy("orders-api", 10)                  # after the last anomalous window
        self.deploy("inventory-api", -5)               # not a direct dependency of orders-api
        self.deploy("orders-api", -5, environment="staging")
        context = build_incident_context(incident)
        self.assertEqual(context["schema_version"], "root-cause-context.v4")
        rows = context["deployments"]
        self.assertEqual([row["evidence_id"] for row in rows],
                         [f"deployment:{during.pk}", f"deployment:{member.pk}", f"deployment:{dependency.pk}"])
        self.assertEqual(rows[0]["minutes_before_start"], -7)
        self.assertEqual((rows[1]["relation"], rows[1]["minutes_before_start"]), ("member", 12))
        self.assertEqual((rows[2]["relation"], rows[2]["minutes_before_start"]), ("dependency", 30))
        self.assertIn(f"deployment:{member.pk}", context["evidence_ids"])
        self.assertTrue(context["availability"]["deployments"])

    def test_context_keeps_the_ten_newest_releases(self):
        incident = self.open_incident()
        for minute in range(12):
            self.deploy("orders-api", -minute - 1, f"v{minute}")
        rows = build_incident_context(incident)["deployments"]
        self.assertEqual([row["deployment_id"] for row in rows], [f"v{minute}" for minute in range(10)])

    def test_context_without_releases_keeps_availability_false(self):
        incident = self.open_incident()
        context = build_incident_context(incident)
        self.assertEqual(context["deployments"], [])
        self.assertFalse(context["availability"]["deployments"])

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "openai", "INCIDENT_LLM_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "test-model"})
    def test_prompt_gets_aliased_releases_without_commit_or_description(self, urlopen):
        incident = self.open_incident()
        self.deploy("orders-api", -12, "private-release", commit="abcdef1234", description="private change note")
        self.deploy("payments-api", -30, "private-payments-release")
        context = build_incident_context(incident)
        release_id = context["deployments"][0]["evidence_id"]
        payload = {"probable_root_cause": "service_2 deployment_2 yayını kontrol edilmeli", "confidence": 0.5,
                   "evidence_ids": [f"e{context['evidence_ids'].index(release_id) + 1}"],
                   "alternative_hypotheses": [], "next_steps": [], "root_service": "service_1"}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps(payload)},
            ]}],
        }).encode()
        _, result = call_external_llm(context)
        body = urlopen.call_args.args[0].data.decode()
        for private in ("orders-api", "payments-api", "private-release", "abcdef1234", "private change note"):
            self.assertNotIn(private, body)
        self.assertIn("a lead worth checking, not proof of causation", body)
        sent = json.loads(json.loads(body)["input"])
        self.assertEqual(sent["schema_version"], "root-cause-provider-context.v4")
        self.assertEqual(sent["services"], ["service_1"])
        self.assertEqual(
            [(row["service"], row["relation"], row["minutes_before_start"]) for row in sent["deployments"]],
            [("service_1", "member", 12), ("service_2", "dependency", 30)],
        )
        self.assertEqual(result["evidence_ids"], [release_id])
        self.assertEqual(result["probable_root_cause"], "payments-api private-release yayını kontrol edilmeli")
        self.assertEqual(result["prompt_version"], "root-cause-prompt.v7")

    def test_incident_detail_carries_the_releases(self):
        from sentinel.tests.helpers import create_superuser

        incident = self.open_incident()
        self.deploy("orders-api", -12, "v2.0.1", description="Servis yeniden başlatıldı")
        admin = create_superuser()
        response = APIClient().get(f"/api/incidents/v1/{incident.pk}/", {"environment": "local", "service": "*"},
                                   HTTP_AUTHORIZATION=bearer_token(admin))
        rows = response.json()["incident"]["context"]["deployments"]
        self.assertEqual((rows[0]["service"], rows[0]["deployment_id"], rows[0]["description"]),
                         ("orders-api", "v2.0.1", "Servis yeniden başlatıldı"))


class DeploymentMembershipTests(TestCase):
    def test_member_of_another_workspace_cannot_read_demo_releases(self):
        DeploymentEvent.objects.create(event_id=uuid.uuid4(), deployed_at=timezone.now(), environment="local",
                                       service="orders-api", deployment_id="v1")
        workspace = Workspace.objects.create(name="Acme", slug="acme")
        make_member(workspace, "owner2@acme.test", role=WorkspaceMembership.Role.OWNER)
        with use_workspace(workspace):
            self.assertFalse(DeploymentEvent.objects.exists())
