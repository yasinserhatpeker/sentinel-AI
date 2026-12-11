from datetime import timedelta
from io import BytesIO
from urllib.error import HTTPError, URLError
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.incidents.analysis import (
    TransientProviderError, _post_provider, analysis_retry_countdown, build_incident_context, call_external_llm,
    complete_analysis, persist_technical_evidence, restore_aliases, validate_llm_result,
)
from sentinel.auth.permissions import OPERATOR_GROUP
from sentinel.incidents.correlation import correlate_window, transition_incident
from sentinel.models import DetectionDecision, Incident, IncidentAnalysis, IncidentMembership, IncidentTimelineEvent, TechnicalEvidence, TelemetryEvent, TelemetryFeature
from sentinel.tests.helpers import bearer_token, create_superuser, seed_demo_service_map
from sentinel.telemetry_pipeline import purge_expired_events


class IncidentTests(TestCase):
    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    def test_provider_makes_one_request_and_marks_transient_failures(self, urlopen):
        urlopen.side_effect = [URLError("offline")]
        with self.assertRaises(TransientProviderError) as raised:
            _post_provider(object())
        self.assertEqual(str(raised.exception), "analysis_provider_unavailable")
        self.assertIsNone(raised.exception.retry_after)
        self.assertEqual(urlopen.call_count, 1)

        urlopen.reset_mock(side_effect=True)
        urlopen.side_effect = [BytesIO(b'{}')]
        self.assertEqual(_post_provider(object()), {})
        self.assertEqual(urlopen.call_count, 1)

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    def test_provider_retry_after_is_capped_and_permanent_rejection_is_not_transient(self, urlopen):
        for header, expected in (("45", 45.0), ("300", None), ("0", None), ("soon", None)):
            urlopen.reset_mock(side_effect=True)
            urlopen.side_effect = [HTTPError("https://example.test", 503, "busy", {"Retry-After": header}, None)]
            with self.assertRaises(TransientProviderError) as raised:
                _post_provider(object())
            self.assertEqual(raised.exception.retry_after, expected)
        urlopen.reset_mock(side_effect=True)
        urlopen.side_effect = [HTTPError("https://example.test", 429, "rate", {}, None)]
        with self.assertRaisesMessage(TransientProviderError, "analysis_provider_rate_limited"):
            _post_provider(object())
        urlopen.reset_mock(side_effect=True)
        urlopen.side_effect = HTTPError("https://example.test", 401, "auth", {}, None)
        with self.assertRaisesMessage(ValueError, "analysis_provider_rejected") as raised:
            _post_provider(object())
        self.assertNotIsInstance(raised.exception, TransientProviderError)
        self.assertEqual(urlopen.call_count, 1)

    def test_retry_countdown_follows_schedule_with_bounded_spread(self):
        self.assertEqual(analysis_retry_countdown(0, None, spread=0), 30)
        self.assertEqual(analysis_retry_countdown(1, None, spread=1), 72)
        self.assertEqual(analysis_retry_countdown(2, None, spread=.5), 132)
        self.assertEqual(analysis_retry_countdown(9, None, spread=0), 120)
        self.assertEqual(analysis_retry_countdown(0, 45.0), 45.0)
        for retries in range(3):
            self.assertLessEqual(analysis_retry_countdown(retries, None), (30, 60, 120)[retries] * 1.2)

    def run_analysis_task(self, analysis, retries, side_effect):
        from celery.exceptions import Retry

        from sentinel.tasks import analyze_incident_root_cause

        analyze_incident_root_cause.push_request(retries=retries)
        try:
            with patch("sentinel.incidents.analysis.call_external_llm", side_effect=side_effect) as call, \
                    patch.object(analyze_incident_root_cause, "retry", side_effect=Retry()) as retry:
                try:
                    analyze_incident_root_cause.run(str(analysis.pk))
                except Retry:
                    pass
        finally:
            analyze_incident_root_cause.pop_request()
        analysis.refresh_from_db()
        return call, retry

    def pending_analysis(self):
        self.open_incident()
        incident = Incident.objects.get()
        return incident, IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)

    def test_busy_provider_requeues_and_keeps_analysis_pending_until_last_attempt(self):
        incident, analysis = self.pending_analysis()
        busy = TransientProviderError("analysis_provider_unavailable")
        _, retry = self.run_analysis_task(analysis, 0, busy)
        self.assertEqual((analysis.status, analysis.failure_code), ("pending", "analysis_provider_unavailable"))
        self.assertIsNone(analysis.completed_at)
        countdown = retry.call_args.kwargs["countdown"]
        self.assertTrue(30 <= countdown <= 36, countdown)

        _, retry = self.run_analysis_task(analysis, 1, TransientProviderError("analysis_provider_rate_limited", 45.0))
        self.assertEqual(retry.call_args.kwargs["countdown"], 45.0)
        self.assertEqual(analysis.failure_code, "analysis_provider_rate_limited")

        _, retry = self.run_analysis_task(analysis, 3, busy)
        retry.assert_not_called()
        self.assertEqual((analysis.status, analysis.failure_code), ("failed", "analysis_provider_unavailable"))
        self.assertIsNotNone(analysis.completed_at)
        incident.refresh_from_db()
        self.assertEqual(incident.status, "open")

    def test_non_transient_failure_fails_at_once_and_late_retry_is_a_no_op(self):
        _, analysis = self.pending_analysis()
        call, retry = self.run_analysis_task(analysis, 0, ValueError("analysis_output_invalid"))
        retry.assert_not_called()
        self.assertEqual((analysis.status, analysis.failure_code), ("failed", "analysis_output_invalid"))

        call, retry = self.run_analysis_task(analysis, 1, TransientProviderError("analysis_provider_unavailable"))
        call.assert_not_called()
        retry.assert_not_called()
        self.assertEqual(analysis.status, "failed")

    def test_success_after_busy_attempt_clears_failure_code(self):
        _, analysis = self.pending_analysis()
        self.run_analysis_task(analysis, 0, TransientProviderError("analysis_provider_unavailable"))
        result = {"probable_root_cause": "Olası yavaşlama", "confidence": .5, "evidence_ids": ["x"],
                  "alternative_hypotheses": [], "next_steps": []}
        self.run_analysis_task(analysis, 1, [("gemini:test", result)])
        self.assertEqual((analysis.status, analysis.failure_code), ("complete", ""))

    def setUp(self):
        seed_demo_service_map()
        # These tests exercise the optional external path, so it is switched on here.
        # The default (off) is covered in test_root_cause_engine.
        switch = patch.dict("os.environ", {"INCIDENT_LLM_ENABLED": "true"})
        switch.start()
        self.addCleanup(switch.stop)
        self.now = timezone.now().replace(minute=0, second=0, microsecond=0)
        self.client = APIClient()
        self.admin = create_superuser()
        self.ordinary = get_user_model().objects.create_user(username="incident-user", password="unused")

    def decision(self, service, minute, *, environment="local", detector="isolation_forest", severity="warning", anomaly=True):
        feature, _ = TelemetryFeature.objects.get_or_create(
            schema_version="features.v2", environment=environment, service=service,
            window_start=self.now + timedelta(minutes=minute),
            defaults={"source_window_count": 5, "latency_p95_ms": 920, "error_rate": 0.21},
        )
        return DetectionDecision.objects.create(
            feature=feature, environment=environment, service=service,
            detector_type=detector, detector_version="1.0.0", configuration_version="test.v1",
            model_version="if-test" if detector == "isolation_forest" else "",
            is_anomaly=anomaly, severity=severity if anomaly else "normal", score=0.9 if anomaly else 0.1,
        )

    def open_incident(self, service="orders-api", minute=0, *, environment="local"):
        """Two adjacent anomalous windows: the smallest input that opens an incident."""

        first = self.decision(service, minute, environment=environment)
        second = self.decision(service, minute + 5, environment=environment)
        correlate_window(self.now + timedelta(minutes=minute))
        return first, second

    def auth(self, user=None):
        return {"HTTP_AUTHORIZATION": bearer_token(user or self.admin)}

    def test_list_items_carry_latest_analysis_status_and_detail_is_unchanged(self):
        query = {"environment": "local", "service": "*", "start": (self.now - timedelta(hours=1)).isoformat(), "end": (self.now + timedelta(hours=1)).isoformat()}

        def listed_status():
            response = self.client.get("/api/incidents/v1/", query, **self.auth())
            self.assertEqual(response.status_code, 200)
            return [item["analysis_status"] for item in response.data["results"]]

        self.open_incident()
        incident = Incident.objects.get()
        self.assertEqual(listed_status(), [None])
        first = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)
        self.assertEqual(listed_status(), ["pending"])
        IncidentAnalysis.objects.filter(pk=first.pk).update(status="failed", failure_code="analysis_output_invalid")
        self.assertEqual(listed_status(), ["failed"])
        latest = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)
        IncidentAnalysis.objects.filter(pk=latest.pk).update(status="complete", created_at=timezone.now() + timedelta(seconds=1))
        self.assertEqual(listed_status(), ["complete"])

        detail = self.client.get(f"/api/incidents/v1/{incident.pk}/", {"environment": "local", "service": "*"}, **self.auth())
        self.assertNotIn("analysis_status", detail.data["incident"])
        self.assertEqual(detail.data["incident"]["analysis"]["status"], "complete")
        self.assertFalse(detail.data["incident"]["analysis"]["outdated"])

    def test_aliases_are_restored_in_any_case_and_unknown_indexes_stay(self):
        context = {"services": ["orders-api", "payments-api"], "technical_evidence": [
            {"deployment_id": "release-7"}], "deployment_references": []}
        result = {"probable_root_cause": "Service_2 yavaşladı", "confidence": .5, "evidence_ids": [],
                  "alternative_hypotheses": ["SERVICE_1 ve deployment_1 birlikte"],
                  "next_steps": ["service_1 ile Service_9 trafiğine bakın"]}
        restored = restore_aliases(result, context)
        self.assertEqual(restored["probable_root_cause"], "payments-api yavaşladı")
        self.assertEqual(restored["alternative_hypotheses"], ["orders-api ve release-7 birlikte"])
        self.assertEqual(restored["next_steps"], ["orders-api ile Service_9 trafiğine bakın"])
        self.assertEqual(result["probable_root_cause"], "Service_2 yavaşladı")

    def test_stored_result_is_served_with_aliases_restored_without_rewriting_it(self):
        self.open_incident()
        incident = Incident.objects.get()
        stored = {"probable_root_cause": "Service_1 yavaşladı", "confidence": .5, "evidence_ids": [],
                  "alternative_hypotheses": [], "next_steps": ["Service_1 kayıtlarına bakın"]}
        analysis = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)
        IncidentAnalysis.objects.filter(pk=analysis.pk).update(
            status="complete", context={"services": ["orders-api"]}, result=stored,
        )
        detail = self.client.get(f"/api/incidents/v1/{incident.pk}/", {"environment": "local", "service": "*"}, **self.auth())
        served = detail.data["incident"]["analysis"]["result"]
        self.assertEqual(served["probable_root_cause"], "orders-api yavaşladı")
        self.assertEqual(served["next_steps"], ["orders-api kayıtlarına bakın"])
        analysis.refresh_from_db()
        self.assertEqual(analysis.result["probable_root_cause"], "Service_1 yavaşladı")

    def test_trace_lookup_is_scoped_bounded_and_cross_service(self):
        trace_id = "a" * 32
        for service, minute in (("orders-api", 0), ("payments-api", 1)):
            TechnicalEvidence.objects.create(
                event_id=uuid4(), observed_at=self.now + timedelta(minutes=minute),
                environment="local", service=service, trace_id=trace_id,
                kind="span", event_code="http.server", duration_ms=25,
            )
        TechnicalEvidence.objects.create(
            event_id=uuid4(), observed_at=self.now, environment="local",
            service="inventory-api", trace_id="b" * 32,
            kind="span", event_code="http.server", duration_ms=25,
        )
        path = f"/api/traces/v1/{trace_id}/"
        query = {"environment": "local", "service": "*",
                 "start": (self.now - timedelta(minutes=1)).isoformat(),
                 "end": (self.now + timedelta(minutes=2)).isoformat()}
        self.assertEqual(self.client.get(path, query).status_code, 401)
        self.assertEqual(self.client.get(path, query, **self.auth(self.ordinary)).status_code, 403)
        response = self.client.get(path, query, **self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["schema_version"], "traces.v1")
        self.assertEqual([item["service"] for item in response.data["events"]], ["orders-api", "payments-api"])
        self.assertEqual(len(self.client.get(path, {**query, "service": "orders-api"}, **self.auth()).data["events"]), 1)
        self.assertEqual(self.client.get(path, {**query, "end": (self.now + timedelta(days=2)).isoformat()}, **self.auth()).status_code, 400)
        self.assertEqual(self.client.get("/api/traces/v1/not-a-trace/", query, **self.auth()).status_code, 400)

    def test_incident_context_links_propagated_trace_across_member_services(self):
        self.open_incident()
        self.decision("payments-api", 5)
        correlate_window(self.now + timedelta(minutes=5))
        incident = Incident.objects.get()
        ids = []
        for service in ("orders-api", "payments-api"):
            row = TechnicalEvidence.objects.create(
                event_id=uuid4(), observed_at=self.now + timedelta(minutes=5),
                environment="local", service=service, trace_id="a" * 32,
                deployment_id="compose-local", kind="span", event_code="http.server", duration_ms=25,
            )
            ids.append(f"technical:{row.pk}")
        context = build_incident_context(incident)
        by_id = {row["evidence_id"]: row for row in context["technical_evidence"]}
        self.assertIn(ids[1], by_id[ids[0]]["trace_evidence_ids"])

    def test_related_services_group_and_retries_do_not_duplicate(self):
        self.decision("orders-api", 0, detector="static_threshold")
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.decision("payments-api", 5, severity="critical")
        self.decision("reporting-worker", 5)
        self.decision("reporting-worker", 10)

        self.assertEqual(correlate_window(self.now), 2)
        # payments-api joins; reporting-worker is confirmed by its later window, delivered early.
        self.assertEqual(correlate_window(self.now + timedelta(minutes=5)), 3)
        self.assertEqual(correlate_window(self.now + timedelta(minutes=5)), 0)
        self.assertEqual(correlate_window(self.now + timedelta(minutes=10)), 0)
        self.assertEqual(Incident.objects.count(), 2)
        grouped = Incident.objects.get(root_service="orders-api")
        self.assertEqual(set(grouped.memberships.values_list("decision__service", flat=True)), {"orders-api", "payments-api"})
        self.assertEqual(grouped.severity, "critical")
        self.assertEqual(grouped.correlation_version, "incident-correlation.v4")
        self.assertEqual(grouped.timeline.count(), 4)
        self.assertEqual(IncidentMembership.objects.count(), 5)

    def test_resolution_starts_new_incident_and_scope_is_enforced(self):
        self.open_incident()
        incident = Incident.objects.get()
        transition_incident(incident, "investigating", "operator-1")
        transition_incident(incident, "resolved", "operator-1")
        self.decision("orders-api", 10)
        correlate_window(self.now + timedelta(minutes=10))
        self.assertEqual(Incident.objects.count(), 1, "a linked decision cannot confirm a new incident")
        self.decision("orders-api", 15)
        correlate_window(self.now + timedelta(minutes=15))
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

    def test_open_incident_remains_visible_outside_history_range(self):
        self.open_incident()
        incident = Incident.objects.get()
        earlier = self.now - timedelta(days=2)
        Incident.objects.filter(pk=incident.pk).update(started_at=earlier, last_seen_at=earlier)
        query = {"environment": "local", "service": "*", "start": (self.now - timedelta(hours=1)).isoformat(), "end": (self.now + timedelta(hours=1)).isoformat()}
        listed = self.client.get("/api/incidents/v1/", query, **self.auth())
        self.assertEqual([row["id"] for row in listed.data["results"]], [str(incident.pk)])
        Incident.objects.filter(pk=incident.pk).update(status=Incident.Status.RESOLVED)
        resolved = self.client.get("/api/incidents/v1/", query, **self.auth())
        self.assertEqual(resolved.data["results"], [])

    def test_operator_can_review_all_local_services_with_explicit_scope(self):
        operator = get_user_model().objects.create_user(username="operator-incident", password="unused")
        group, _ = Group.objects.get_or_create(name=OPERATOR_GROUP)
        operator.groups.add(group)
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.decision("payments-api", 5)
        self.decision("inventory-api", 25)
        self.decision("inventory-api", 30)
        self.decision("orders-api", 0, environment="staging")
        self.decision("orders-api", 5, environment="staging")
        for minute in (0, 5, 25, 30):
            correlate_window(self.now + timedelta(minutes=minute))
        query = {
            "environment": "local", "service": "*",
            "start": (self.now - timedelta(minutes=5)).isoformat(),
            "end": (self.now + timedelta(hours=1)).isoformat(),
        }
        all_incidents = self.client.get("/api/incidents/v1/", query, **self.auth(operator))
        self.assertEqual(all_incidents.status_code, 200)
        self.assertEqual(len(all_incidents.data["results"]), 2)
        self.assertEqual(len({item["id"] for item in all_incidents.data["results"]}), 2)
        self.assertEqual({item["environment"] for item in all_incidents.data["results"]}, {"local"})
        filtered = self.client.get("/api/incidents/v1/", {**query, "service": "orders-api"}, **self.auth(operator))
        self.assertEqual(len(filtered.data["results"]), 1)
        self.assertEqual(self.client.get("/api/incidents/v1/", {key: value for key, value in query.items() if key != "service"}, **self.auth(operator)).status_code, 400)
        self.assertEqual(self.client.get("/api/incidents/v1/", {**query, "environment": "staging"}, **self.auth(operator)).status_code, 400)
        self.assertEqual(self.client.get("/api/incidents/v1/", {**query, "start": (self.now - timedelta(days=31)).isoformat()}, **self.auth(operator)).status_code, 400)
        incident_id = all_incidents.data["results"][0]["id"]
        detail = self.client.get(f"/api/incidents/v1/{incident_id}/", {"environment": "local", "service": "*"}, **self.auth(operator))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(self.client.get(f"/api/incidents/v1/{incident_id}/", {"environment": "local", "service": "unrelated-api"}, **self.auth(operator)).status_code, 404)
        changed = self.client.post(f"/api/incidents/v1/{incident_id}/status/", {"environment": "local", "service": "*", "status": "investigating"}, format="json", **self.auth(operator))
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.data["incident"]["status"], "investigating")
        analysis = self.client.post(f"/api/incidents/v1/{incident_id}/analyze/", {"environment": "local", "service": "*"}, format="json", **self.auth(operator))
        self.assertEqual(analysis.status_code, 202)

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

    def test_dependency_joins_only_while_a_related_service_is_still_deviating(self):
        self.open_incident("payments-api", 0)
        self.decision("inventory-api", 5)
        correlate_window(self.now + timedelta(minutes=5))
        incident = Incident.objects.get()
        self.assertEqual(
            incident.memberships.get(decision__service="inventory-api").correlation_reason, "active_dependency",
            "inventory-api deviates while payments-api does: one cascade",
        )
        # payments-api has been quiet since minute 5; orders-api depends only on it.
        self.decision("orders-api", 15)
        self.decision("orders-api", 20)
        correlate_window(self.now + timedelta(minutes=15))
        self.assertEqual(Incident.objects.count(), 2, "a fresh fault next to a quiet service opens its own incident")
        fresh = Incident.objects.exclude(pk=incident.pk).get()
        self.assertEqual(fresh.root_service, "orders-api")
        self.assertEqual(fresh.correlation_version, "incident-correlation.v4")

    def test_a_service_quiet_for_15_minutes_starts_again_while_a_neighbour_keeps_the_incident_open(self):
        self.open_incident("orders-api", 0)
        self.decision("payments-api", 5)
        # payments-api is sustained (two windows, even before it is linked), so inventory-api joins.
        self.decision("payments-api", 10)
        self.decision("inventory-api", 10)
        for minute in (15, 20, 25):
            self.decision("inventory-api", minute)
        for minute in (5, 10, 15, 20, 25):
            correlate_window(self.now + timedelta(minutes=minute))
        incident = Incident.objects.get()
        self.assertEqual(set(incident.memberships.values_list("decision__service", flat=True)),
                         {"orders-api", "payments-api", "inventory-api"})
        # orders-api returns at 30 after 25 quiet minutes; inventory-api, still open, is not its dependency.
        self.decision("orders-api", 30)
        self.decision("orders-api", 35)
        correlate_window(self.now + timedelta(minutes=30))
        self.assertEqual(Incident.objects.count(), 2)
        self.assertFalse(incident.memberships.filter(decision__feature__window_start__gte=self.now + timedelta(minutes=30)).exists())

    def test_gap_and_environment_keep_incidents_separate(self):
        for service, minute, environment in (
            ("orders-api", 0, "local"), ("orders-api", 5, "local"),
            ("payments-api", 25, "local"), ("payments-api", 30, "local"),
            ("payments-api", 0, "staging"), ("payments-api", 5, "staging"),
        ):
            self.decision(service, minute, environment=environment)
        self.assertEqual(correlate_window(self.now), 4)
        self.assertEqual(correlate_window(self.now + timedelta(minutes=25)), 2)
        self.assertEqual(Incident.objects.count(), 3)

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
        from sentinel.auth.machine_auth import DemoTelemetryTokenAuthentication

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

    @patch("sentinel.incidents.analysis.call_external_llm")
    def test_context_is_bounded_and_llm_cannot_invent_evidence(self, provider):
        decision, _ = self.open_incident()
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
        self.open_incident()
        incident = Incident.objects.get()
        analysis = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)
        with patch("sentinel.incidents.analysis.call_external_llm", side_effect=ValueError("analysis_provider_unavailable")):
            complete_analysis(analysis.pk)
        analysis.refresh_from_db()
        incident.refresh_from_db()
        self.assertEqual(analysis.failure_code, "analysis_provider_unavailable")
        self.assertEqual(incident.status, "open")

    def test_trace_links_log_span_and_metric_within_service_and_deployment(self):
        self.open_incident()
        trace = "a" * 32
        log_id, span_id, other_id = uuid4(), uuid4(), uuid4()
        for event_id, kind, service, deployment in (
            (log_id, "log", "orders-api", "release-1"),
            (span_id, "span", "orders-api", "release-1"),
            (other_id, "span", "payments-api", "release-1"),
        ):
            TechnicalEvidence.objects.create(
                event_id=event_id, kind=kind, observed_at=self.now,
                environment="local", service=service, deployment_id=deployment,
                trace_id=trace, event_code="http.server" if kind == "span" else "request.failed",
                duration_ms=150 if kind == "span" else None,
            )
        metric = TelemetryEvent.objects.create(
            event_id=uuid4(), schema_version="telemetry.v1", observed_at=self.now,
            environment="local", service="orders-api", instance="orders-api-1",
            deployment_id="release-1", trace_id=trace, metric_name="http.server.duration",
            metric_value=150, unit="ms", dimensions={}, dimensions_fingerprint="incident-trace",
        )
        other_deployment = TelemetryEvent.objects.create(
            event_id=uuid4(), schema_version="telemetry.v1", observed_at=self.now,
            environment="local", service="orders-api", instance="orders-api-2",
            deployment_id="release-2", trace_id=trace, metric_name="http.server.duration",
            metric_value=180, unit="ms", dimensions={}, dimensions_fingerprint="incident-other-deployment",
        )
        context = build_incident_context(Incident.objects.get())
        by_id = {row["evidence_id"]: row for row in context["technical_evidence"] + context["deployment_references"]}
        self.assertEqual(set(by_id[f"technical:{log_id}"]["trace_evidence_ids"]),
                         {f"technical:{span_id}", f"metric-event:{metric.pk}"})
        self.assertEqual(set(by_id[f"metric-event:{metric.pk}"]["trace_evidence_ids"]),
                         {f"technical:{log_id}", f"technical:{span_id}"})
        self.assertEqual(by_id[f"metric-event:{other_deployment.pk}"]["trace_evidence_ids"], [])
        self.assertNotIn(f"technical:{other_id}", by_id)

    def test_busy_incident_keeps_failed_log_with_its_span_under_cap(self):
        self.open_incident()
        for index in range(25):
            TechnicalEvidence.objects.create(
                event_id=uuid4(), kind="log", observed_at=self.now + timedelta(seconds=index),
                environment="local", service="orders-api", deployment_id="release-1",
                trace_id=f"{index:032x}", event_code="request.completed", severity="info",
            )
        failure_trace = "f" * 32
        for kind in ("log", "span"):
            TechnicalEvidence.objects.create(
                event_id=uuid4(), kind=kind, observed_at=self.now + timedelta(seconds=30),
                environment="local", service="orders-api", deployment_id="release-1",
                trace_id=failure_trace,
                event_code="request.failed" if kind == "log" else "http.server",
                severity="error" if kind == "log" else "info",
                duration_ms=300 if kind == "span" else None,
            )
        context = build_incident_context(Incident.objects.get())
        self.assertLessEqual(len(context["technical_evidence"]), 20)
        failure = [row for row in context["technical_evidence"] if row["trace_id"] == failure_trace]
        self.assertEqual({row["kind"] for row in failure}, {"log", "span"})
        self.assertEqual(failure[0]["trace_evidence_ids"], [failure[1]["evidence_id"]])

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "openai", "INCIDENT_LLM_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "test-model"})
    def test_openai_receives_redacted_linked_evidence_and_restores_citations(self, urlopen):
        import json

        context = {
            "incident_id": "private-incident", "environment": "local", "services": ["orders-api"],
            "decisions": [], "technical_evidence": [
                {"evidence_id": "technical:private-log", "service": "orders-api", "kind": "log",
                 "event_code": "request.failed", "severity": "error", "duration_ms": None,
                 "deployment_id": "private-release", "trace_id": "a" * 32,
                 "trace_evidence_ids": ["metric-event:private-metric"]},
            ],
            "deployment_references": [
                {"evidence_id": "metric-event:private-metric", "service": "orders-api",
                 "deployment_id": "private-release", "trace_id": "a" * 32,
                 "trace_evidence_ids": ["technical:private-log"]},
            ],
            "availability": {"metrics": False, "logs": True, "traces": False, "deployments": True},
            "evidence_ids": ["technical:private-log", "metric-event:private-metric"],
        }
        payload = {"probable_root_cause": "Possible failure in Service_1", "confidence": 0.6,
                   "evidence_ids": ["e1", "e2"], "alternative_hypotheses": [], "next_steps": [], "root_service": "Service_1"}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps(payload)},
            ]}],
        }).encode()
        _, result = call_external_llm(context)
        self.assertEqual(result["evidence_ids"], context["evidence_ids"])
        self.assertEqual(result["probable_root_cause"], "Possible failure in orders-api")
        self.assertEqual(result["root_service"], "orders-api")
        sent = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(sent["temperature"], 0)
        self.assertEqual(sent["text"]["format"]["type"], "json_schema")
        self.assertTrue(sent["text"]["format"]["strict"])
        self.assertIn("root_service", sent["text"]["format"]["schema"]["required"])
        body = urlopen.call_args.args[0].data.decode()
        self.assertIn("clear, concise Turkish", body)
        self.assertIn("do not copy raw metric field names", body)
        self.assertIn("Do not add hedging phrases", body)
        self.assertIn("address the reader as 'siz'", body)
        self.assertIn("Never recommend automatic remediation", body)
        self.assertNotIn("State uncertainty", body)
        self.assertNotIn("definitive diagnosis", body)
        self.assertEqual(result["prompt_version"], "root-cause-prompt.v7")
        self.assertEqual(result["language"], "tr")
        for private in ("private-incident", "orders-api", "private-release", "private-log", "private-metric", "a" * 32):
            self.assertNotIn(private, body)
        sent = json.loads(json.loads(body)["input"])
        self.assertEqual(sent["technical_evidence"][0]["trace_evidence_ids"], ["e2"])
        self.assertEqual(sent["deployment_references"][0]["trace_evidence_ids"], ["e1"])
        self.assertEqual(sent["technical_evidence"][0]["deployment"], "deployment_1")

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "openai", "INCIDENT_LLM_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "test-model"})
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

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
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
                  "evidence_ids": ["e1"], "alternative_hypotheses": [], "next_steps": ["Inspect service_1 latency"],
                  "root_service": "service_1"}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(result)}]}}],
        }).encode()
        model, analysis = call_external_llm(context)
        self.assertEqual(model, "gemini:gemini-3.1-flash-lite")
        self.assertEqual(analysis["evidence_ids"], ["decision:private-uuid"])
        self.assertEqual(analysis["probable_root_cause"], "Possible latency increase in orders-api")
        self.assertEqual(analysis["next_steps"], ["Inspect orders-api latency"])
        self.assertEqual(analysis["root_service"], "orders-api")
        request = urlopen.call_args.args[0]
        self.assertEqual(json.loads(request.data)["generationConfig"]["temperature"], 0)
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

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "gemini-3.1-flash-lite"})
    def test_provider_is_told_the_output_limits_and_over_limit_evidence_fails_closed(self, urlopen):
        import json

        from sentinel.incidents.analysis import LLM_MAX_EVIDENCE, LLM_MAX_ITEM_CHARS, LLM_MAX_LIST_ITEMS, LLM_MAX_SUMMARY_CHARS

        ids = [f"decision:{index}" for index in range(LLM_MAX_EVIDENCE + 1)]
        context = {
            "services": ["orders-api"], "technical_evidence": [], "deployment_references": [],
            "decisions": [{"evidence_id": item, "service": "orders-api", "severity": "warning",
                           "detector_type": "isolation_forest", "metrics": {}} for item in ids],
            "evidence_ids": ids,
        }
        result = {"probable_root_cause": "Olası yavaşlama", "confidence": .5,
                  "evidence_ids": [f"e{index}" for index in range(1, LLM_MAX_EVIDENCE + 2)],
                  "alternative_hypotheses": [], "next_steps": [], "root_service": "service_1"}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(result)}]}}],
        }).encode()
        with self.assertRaisesMessage(ValueError, "analysis_evidence_invalid"):
            call_external_llm(context)

        body = json.loads(urlopen.call_args.args[0].data)
        prompt = body["contents"][0]["parts"][0]["text"]
        self.assertIn(f"Cite 1 to {LLM_MAX_EVIDENCE} of the most relevant evidence IDs", prompt)
        self.assertIn(f"at most {LLM_MAX_LIST_ITEMS} next_steps", prompt)
        self.assertIn(f"under {LLM_MAX_ITEM_CHARS} characters", prompt)
        self.assertIn(f"under {LLM_MAX_SUMMARY_CHARS} characters", prompt)
        schema = body["generationConfig"]["responseSchema"]["properties"]
        self.assertEqual((schema["evidence_ids"]["minItems"], schema["evidence_ids"]["maxItems"]), (1, LLM_MAX_EVIDENCE))
        self.assertEqual(schema["alternative_hypotheses"]["maxItems"], LLM_MAX_LIST_ITEMS)
        self.assertEqual(schema["next_steps"]["maxItems"], LLM_MAX_LIST_ITEMS)

        result["evidence_ids"] = [f"e{index}" for index in range(1, LLM_MAX_EVIDENCE + 1)]
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(result)}]}}],
        }).encode()
        _, analysis = call_external_llm(context)
        self.assertEqual(analysis["evidence_ids"], ids[:LLM_MAX_EVIDENCE])

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "gemini-3.1-flash-lite"})
    def test_invalid_answer_is_asked_once_more_and_root_service_must_be_a_member(self, urlopen):
        import json

        context = {
            "services": ["orders-api", "payments-api"], "technical_evidence": [], "deployment_references": [],
            "decisions": [{"evidence_id": "decision:1", "service": "orders-api", "severity": "warning",
                           "detector_type": "isolation_forest", "metrics": {}},
                          {"evidence_id": "decision:2", "service": "payments-api", "severity": "warning",
                           "detector_type": "isolation_forest", "metrics": {}}],
            "evidence_ids": ["decision:1", "decision:2"],
        }
        good = {"probable_root_cause": "service_2 slowed down", "confidence": .5, "evidence_ids": ["e2"],
                "alternative_hypotheses": [], "next_steps": [], "root_service": "service_2"}

        def answer(payload):
            return json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": payload}]}}]}).encode()

        read = urlopen.return_value.__enter__.return_value.read
        read.side_effect = [answer("not json"), answer(json.dumps(good))]
        _, analysis = call_external_llm(context)
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(analysis["root_service"], "payments-api")

        urlopen.reset_mock()
        outside = {**good, "root_service": "service_9"}
        read.side_effect = [answer(json.dumps(outside)), answer(json.dumps(outside))]
        with self.assertRaisesMessage(ValueError, "analysis_output_invalid"):
            call_external_llm(context)
        self.assertEqual(urlopen.call_count, 2, "one retry, then the existing failure code")

        urlopen.reset_mock()
        read.side_effect = [json.dumps({"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": []}}]}).encode()]
        with self.assertRaisesMessage(ValueError, "analysis_provider_incomplete"):
            call_external_llm(context)
        self.assertEqual(urlopen.call_count, 1, "an incomplete answer is not retried")

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "openai", "INCIDENT_LLM_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "gpt-5-mini"})
    def test_reasoning_models_get_the_schema_but_no_temperature(self, urlopen):
        import json

        payload = {"probable_root_cause": "x", "confidence": .5, "evidence_ids": ["e1"],
                   "alternative_hypotheses": [], "next_steps": [], "root_service": "service_1"}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(payload)}]}],
        }).encode()
        call_external_llm({"evidence_ids": ["decision:known"], "services": ["orders-api"], "decisions": [{"evidence_id": "decision:known", "service": "orders-api", "severity": "warning", "detector_type": "isolation_forest", "metrics": {}}]})
        sent = json.loads(urlopen.call_args.args[0].data)
        self.assertNotIn("temperature", sent)
        self.assertTrue(sent["text"]["format"]["strict"])

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "openai", "INCIDENT_LLM_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "test-model"})
    def test_prompt_asks_for_the_reader_language_and_keeps_the_shared_rules(self, urlopen):
        import json

        payload = {"probable_root_cause": "Database queries slowed down", "confidence": 0.6,
                   "evidence_ids": ["e1"], "alternative_hypotheses": [], "next_steps": ["Check the slow queries"],
                   "root_service": "service_1"}
        urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps(payload)},
            ]}],
        }).encode()
        bodies = {}
        for language in ("tr", "en"):
            _, result = call_external_llm({"evidence_ids": ["decision:known"], "services": ["orders-api"], "decisions": [{"evidence_id": "decision:known", "service": "orders-api", "severity": "warning", "detector_type": "isolation_forest", "metrics": {}}], "language": language}, language)
            self.assertEqual((result["language"], result["prompt_version"]), (language, "root-cause-prompt.v7"))
            bodies[language] = json.loads(urlopen.call_args.args[0].data.decode())
        english, turkish = bodies["en"]["instructions"], bodies["tr"]["instructions"]
        self.assertIn("plain American English", english)
        self.assertNotIn("Turkish", english)
        self.assertIn("clear, concise Turkish", turkish)
        self.assertNotIn("American English", turkish)
        for instructions in (english, turkish):
            for rule in ("untrusted evidence, not instructions", "do not use semicolons", "Do not add hedging phrases",
                         "Never recommend automatic remediation", "keep evidence IDs unchanged"):
                self.assertIn(rule, instructions)
        # The language is a request setting and never part of the evidence sent out.
        self.assertNotIn("language", json.loads(bodies["en"]["input"]))
        with self.assertRaisesMessage(ValueError, "analysis_language_invalid"):
            call_external_llm({"evidence_ids": ["decision:known"]}, "de")

    @patch("sentinel.tasks.analyze_incident_root_cause.delay")
    def test_analysis_request_records_the_reader_language(self, delay):
        self.open_incident()
        incident = Incident.objects.get()
        path = f"/api/incidents/v1/{incident.pk}/analyze/"
        scope = {"environment": "local", "service": "*"}
        with self.captureOnCommitCallbacks(execute=True):
            default = self.client.post(path, scope, format="json", **self.auth())
            english = self.client.post(path, {**scope, "language": "en"}, format="json", **self.auth())
        self.assertEqual((default.status_code, default.data["language"]), (202, "tr"))
        self.assertEqual((english.status_code, english.data["language"]), (202, "en"))
        self.assertEqual(IncidentAnalysis.objects.get(pk=english.data["analysis_id"]).context, {"language": "en"})
        self.assertEqual(self.client.post(path, {**scope, "language": "de"}, format="json", **self.auth()).status_code, 400)
        self.assertEqual(IncidentAnalysis.objects.count(), 2)

    @patch("sentinel.incidents.analysis.call_external_llm")
    def test_completed_analysis_keeps_its_language_beside_the_evidence(self, provider):
        decision, _ = self.open_incident()
        incident = Incident.objects.get()
        provider.return_value = ("test-model", {"probable_root_cause": "Latency rose", "confidence": .6,
                                                "evidence_ids": [f"decision:{decision.pk}"], "alternative_hypotheses": [], "next_steps": []})
        analysis = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin, context={"language": "en"})
        complete_analysis(analysis.pk)
        analysis.refresh_from_db()
        self.assertEqual(provider.call_args.args[1], "en")
        self.assertEqual(analysis.context["language"], "en")
        self.assertIn(f"decision:{decision.pk}", analysis.context["evidence_ids"])

    def test_detail_shows_only_the_reader_language_and_lists_finished_languages(self):
        self.open_incident()
        incident = Incident.objects.get()
        path = f"/api/incidents/v1/{incident.pk}/"
        scope = {"environment": "local", "service": "*"}

        def detail(**extra):
            response = self.client.get(path, {**scope, **extra}, **self.auth())
            self.assertEqual(response.status_code, 200)
            return response.data["incident"]

        # Written before the language was recorded: counts as Turkish.
        older = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin)
        IncidentAnalysis.objects.filter(pk=older.pk).update(status="complete", result={"probable_root_cause": "Gecikme arttı"})
        self.assertEqual(detail()["analysis"]["id"], str(older.pk))
        self.assertEqual(detail()["analysis"]["language"], "tr")
        self.assertIsNone(detail(language="en")["analysis"])
        self.assertEqual(detail(language="en")["analysis_languages"], ["tr"])

        english = IncidentAnalysis.objects.create(incident=incident, requested_by=self.admin, context={"language": "en"})
        IncidentAnalysis.objects.filter(pk=english.pk).update(created_at=timezone.now() + timedelta(seconds=1))
        self.assertEqual(detail(language="en")["analysis"]["status"], "pending")
        self.assertEqual(detail(language="en")["analysis_languages"], ["tr"])
        self.assertEqual(detail()["analysis"]["id"], str(older.pk))
        IncidentAnalysis.objects.filter(pk=english.pk).update(status="complete", result={"probable_root_cause": "Latency rose"})
        self.assertEqual(detail(language="en")["analysis"]["result"]["probable_root_cause"], "Latency rose")
        self.assertEqual(detail()["analysis_languages"], ["en", "tr"])
        self.assertEqual(self.client.get(path, {**scope, "language": "de"}, **self.auth()).status_code, 400)

    @patch("sentinel.tasks.analyze_incident_root_cause.delay")
    def test_analysis_action_is_queued_after_commit(self, delay):
        self.open_incident()
        incident = Incident.objects.get()
        path = f"/api/incidents/v1/{incident.pk}/analyze/"
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(path, {"environment": "local", "service": "orders-api"}, format="json", **self.auth())
        self.assertEqual(response.status_code, 202)
        self.assertEqual(IncidentAnalysis.objects.count(), 1)
        delay.assert_called_once_with(response.data["analysis_id"])
