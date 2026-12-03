from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from demo.incident_analysis import build_incident_context, call_external_llm, complete_analysis, persist_technical_evidence, validate_llm_result
from demo.incidents import correlate_window, transition_incident
from demo.models import DetectionDecision, Incident, IncidentAnalysis, IncidentMembership, IncidentTimelineEvent, TechnicalEvidence, TelemetryFeature
from demo.tests.helpers import bearer_token, create_superuser
from demo.telemetry_ingestion import purge_expired_events


class IncidentTests(TestCase):
    def setUp(self):
        self.now = timezone.now().replace(minute=0, second=0, microsecond=0)
        self.client = APIClient()
        self.admin = create_superuser()
        self.ordinary = get_user_model().objects.create_user(username="incident-user", password="unused")

    def decision(self, service, minute, *, environment="local", detector="isolation_forest", severity="warning"):
        feature, _ = TelemetryFeature.objects.get_or_create(
            schema_version="features.v2", environment=environment, service=service,
            window_start=self.now + timedelta(minutes=minute),
            defaults={"source_window_count": 5, "latency_p95_ms": 920, "error_rate": 0.21},
        )
        return DetectionDecision.objects.create(
            feature=feature, environment=environment, service=service,
            detector_type=detector, detector_version="1.0.0", configuration_version="test.v1",
            model_version="if-test" if detector == "isolation_forest" else "",
            is_anomaly=True, severity=severity, score=0.9,
        )

    def auth(self, user=None):
        return {"HTTP_AUTHORIZATION": bearer_token(user or self.admin)}

    def test_related_services_group_and_retries_do_not_duplicate(self):
        self.decision("orders-api", 0, detector="static_threshold")
        self.decision("orders-api", 0)
        self.decision("payments-api", 5, severity="critical")
        self.decision("reporting-worker", 5)

        self.assertEqual(correlate_window(self.now), 1)
        self.assertEqual(correlate_window(self.now + timedelta(minutes=5)), 2)
        self.assertEqual(correlate_window(self.now + timedelta(minutes=5)), 0)
        self.assertEqual(Incident.objects.count(), 2)
        grouped = Incident.objects.get(root_service="orders-api")
        self.assertEqual(set(grouped.memberships.values_list("decision__service", flat=True)), {"orders-api", "payments-api"})
        self.assertEqual(grouped.severity, "critical")
        self.assertEqual(grouped.timeline.count(), 3)
        self.assertEqual(IncidentMembership.objects.count(), 3)

    def test_resolution_starts_new_incident_and_scope_is_enforced(self):
        self.decision("orders-api", 0)
        correlate_window(self.now)
        incident = Incident.objects.get()
        transition_incident(incident, "investigating", "operator-1")
        transition_incident(incident, "resolved", "operator-1")
        self.decision("orders-api", 5)
        correlate_window(self.now + timedelta(minutes=5))
        self.assertEqual(Incident.objects.count(), 2)
        self.assertEqual(incident.timeline.filter(event_type="status_changed").count(), 2)

        query = {"environment": "local", "service": "orders-api", "start": (self.now - timedelta(hours=1)).isoformat(), "end": (self.now + timedelta(hours=1)).isoformat()}
        self.assertEqual(self.client.get("/api/incidents/v1/", query).status_code, 401)
        self.assertEqual(self.client.get("/api/incidents/v1/", query, **self.auth(self.ordinary)).status_code, 403)
        self.assertEqual(self.client.get("/api/incidents/v1/", {"environment": "local"}, **self.auth()).status_code, 400)
        listed = self.client.get("/api/incidents/v1/", query, **self.auth())
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data["results"]), 2)
        self.assertEqual(self.client.get(f"/api/incidents/v1/{incident.pk}/", {"environment": "local", "service": "inventory-api"}, **self.auth()).status_code, 404)

    def test_detail_and_status_actions_handle_multiple_anomalies_per_service(self):
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        correlate_window(self.now)
        correlate_window(self.now + timedelta(minutes=5))
        incident = Incident.objects.get()
        path = f"/api/incidents/v1/{incident.pk}/"
        scope = {"environment": "local", "service": "orders-api"}
        detail = self.client.get(path, scope, **self.auth())
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["incident"]["anomaly_count"], 2)
        denied = self.client.post(f"{path}status/", {**scope, "status": "investigating"}, format="json", **self.auth(self.ordinary))
        self.assertEqual(denied.status_code, 403)
        changed = self.client.post(f"{path}status/", {**scope, "status": "investigating"}, format="json", **self.auth())
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.data["incident"]["status"], "investigating")
        repeated = self.client.post(f"{path}status/", {**scope, "status": "investigating"}, format="json", **self.auth())
        self.assertEqual(repeated.status_code, 400)
        self.assertEqual(IncidentTimelineEvent.objects.filter(incident=incident, event_type="status_changed").count(), 1)

    def test_gap_and_environment_keep_incidents_separate(self):
        self.decision("orders-api", 0)
        self.decision("payments-api", 20)
        self.decision("payments-api", 0, environment="staging")
        self.assertEqual(correlate_window(self.now), 2)
        self.assertEqual(correlate_window(self.now + timedelta(minutes=20)), 1)
        self.assertEqual(Incident.objects.count(), 3)

    def test_backfill_is_scoped_and_idempotent(self):
        self.decision("orders-api", 0)
        self.decision("payments-api", 5)
        self.decision("orders-api", 0, environment="staging")
        start = (self.now - timedelta(minutes=5)).isoformat()
        end = (self.now + timedelta(minutes=10)).isoformat()
        call_command("backfill_incidents", environment="local", start=start, end=end)
        call_command("backfill_incidents", environment="local", start=start, end=end)
        self.assertEqual(Incident.objects.count(), 1)
        incident = Incident.objects.get()
        self.assertEqual(incident.memberships.count(), 2)
        self.assertEqual(incident.timeline.count(), 3)
        self.assertEqual(incident.started_at, self.now)
        self.assertEqual(incident.last_seen_at, self.now + timedelta(minutes=5))

    def test_technical_evidence_is_bounded_deduplicated_and_retained(self):
        event_id = str(uuid4())
        body = {"schema_version": "technical-evidence.v1", "events": [
            {"event_id": event_id, "observed_at": self.now.isoformat(), "kind": "span", "environment": "local", "service": "orders-api", "trace_id": "f" * 32, "event_code": "http.server", "duration_ms": 120.5},
        ]}
        response = self.client.post("/api/technical-evidence/v1/", body, format="json", **self.auth())
        duplicate = self.client.post("/api/technical-evidence/v1/", body, format="json", **self.auth())
        self.assertEqual(response.status_code, 202)
        self.assertEqual(duplicate.data["duplicates"], 1)
        self.assertEqual(TechnicalEvidence.objects.count(), 1)
        body["events"][0]["message"] = "secret raw log"
        self.assertEqual(self.client.post("/api/technical-evidence/v1/", body, format="json", **self.auth()).status_code, 400)
        TechnicalEvidence.objects.update(ingested_at=timezone.now() - timedelta(days=31))
        self.assertEqual(purge_expired_events(), 1)

    def test_technical_evidence_machine_auth_and_no_raw_fields(self):
        from demo.machine_authentication import DemoTelemetryTokenAuthentication

        body = {"schema_version": "technical-evidence.v1", "events": [{
            "event_id": str(uuid4()), "observed_at": self.now.isoformat(),
            "kind": "log", "environment": "local", "service": "orders-api",
            "event_code": "request.failed", "severity": "error",
        }]}
        self.assertEqual(self.client.post("/api/technical-evidence/v1/", body, format="json").status_code, 401)
        accepted = self.client.post(
            "/api/technical-evidence/v1/", body, format="json",
            HTTP_X_TELEMETRY_SIGNATURE=DemoTelemetryTokenAuthentication.expected_signature(),
        )
        self.assertEqual(accepted.status_code, 202)
        body["events"][0]["raw_message"] = "secret"
        self.assertEqual(self.client.post("/api/technical-evidence/v1/", body, format="json", **self.auth()).status_code, 400)

    @patch("demo.incident_analysis.call_external_llm")
    def test_context_is_bounded_and_llm_cannot_invent_evidence(self, provider):
        decision = self.decision("orders-api", 0)
        correlate_window(self.now)
        incident = Incident.objects.get()
        persist_technical_evidence([{
            "event_id": uuid4(), "observed_at": self.now, "kind": "log", "environment": "local",
            "service": "orders-api", "event_code": "request.failed", "severity": "error",
        }])
        context = build_incident_context(incident)
        self.assertTrue(context["availability"]["logs"])
        self.assertFalse(context["availability"]["traces"])
        self.assertIn(f"decision:{decision.pk}", context["evidence_ids"])
        self.assertNotIn("reasons", context["decisions"][0])
        with self.assertRaisesMessage(ValueError, "analysis_evidence_invalid"):
            validate_llm_result({"probable_root_cause": "possible latency", "confidence": .5, "evidence_ids": ["made-up"], "alternative_hypotheses": [], "next_steps": []}, set(context["evidence_ids"]))
        provider.return_value = ("test-model", {"probable_root_cause": "Possible latency increase", "confidence": .6, "evidence_ids": [f"decision:{decision.pk}"], "alternative_hypotheses": [], "next_steps": ["Inspect service latency"]})
        analysis = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)
        complete_analysis(analysis.pk)
        analysis.refresh_from_db()
        incident.refresh_from_db()
        self.assertEqual(analysis.status, "complete")
        self.assertEqual(incident.status, "open")
        self.assertEqual(analysis.result["evidence_ids"], [f"decision:{decision.pk}"])

    def test_failed_provider_keeps_incident_open(self):
        self.decision("orders-api", 0)
        correlate_window(self.now)
        incident = Incident.objects.get()
        analysis = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)
        with patch("demo.incident_analysis.call_external_llm", side_effect=ValueError("analysis_provider_unavailable")):
            complete_analysis(analysis.pk)
        analysis.refresh_from_db()
        incident.refresh_from_db()
        self.assertEqual(analysis.failure_code, "analysis_provider_unavailable")
        self.assertEqual(incident.status, "open")

    @patch("demo.incident_analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "test-model"})
    def test_provider_response_rejects_fabricated_evidence(self, urlopen):
        import json

        context = {"evidence_ids": ["decision:known"]}
        payload = {"probable_root_cause": "Possible latency", "confidence": 0.6,
                   "evidence_ids": ["decision:invented"], "alternative_hypotheses": [], "next_steps": []}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps(payload)},
            ]}],
        }).encode()
        with self.assertRaisesMessage(ValueError, "analysis_evidence_invalid"):
            call_external_llm(context)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 12)

    @patch("demo.incident_analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "gemini-3.1-flash-lite"})
    def test_free_provider_redacts_identifiers_and_maps_valid_evidence(self, urlopen):
        import json

        context = {
            "incident_id": "private-incident", "environment": "local", "services": ["orders-api"],
            "decisions": [{"evidence_id": "decision:private-uuid", "service": "orders-api", "severity": "warning",
                           "detector_type": "isolation_forest", "metrics": {"latency_p95_ms": 900}}],
            "technical_evidence": [], "deployment_references": [],
            "availability": {"metrics": True, "logs": False, "traces": False, "deployments": False},
            "evidence_ids": ["decision:private-uuid"],
        }
        result = {"probable_root_cause": "Possible latency increase in service_1", "confidence": .5,
                  "evidence_ids": ["e1"], "alternative_hypotheses": [], "next_steps": ["Inspect service_1 latency"]}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(result)}]}}],
        }).encode()
        model, analysis = call_external_llm(context)
        self.assertEqual(model, "gemini:gemini-3.1-flash-lite")
        self.assertEqual(analysis["evidence_ids"], ["decision:private-uuid"])
        self.assertEqual(analysis["probable_root_cause"], "Possible latency increase in orders-api")
        self.assertEqual(analysis["next_steps"], ["Inspect orders-api latency"])
        request = urlopen.call_args.args[0]
        self.assertIn("generativelanguage.googleapis.com", request.full_url)
        body = request.data.decode()
        self.assertNotIn("orders-api", body)
        self.assertNotIn("private-uuid", body)
        self.assertNotIn("private-incident", body)
        self.assertIn("service_1", body)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 12)

        result["evidence_ids"] = ["e999"]
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(result)}]}}],
        }).encode()
        with self.assertRaisesMessage(ValueError, "analysis_evidence_invalid"):
            call_external_llm(context)

    @patch("demo.tasks.analyze_incident_root_cause.delay")
    def test_analysis_action_is_queued_after_commit(self, delay):
        self.decision("orders-api", 0)
        correlate_window(self.now)
        incident = Incident.objects.get()
        path = f"/api/incidents/v1/{incident.pk}/analyze/"
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(path, {"environment": "local", "service": "orders-api"}, format="json", **self.auth())
        self.assertEqual(response.status_code, 202)
        self.assertEqual(IncidentAnalysis.objects.count(), 1)
        delay.assert_called_once_with(response.data["analysis_id"])
