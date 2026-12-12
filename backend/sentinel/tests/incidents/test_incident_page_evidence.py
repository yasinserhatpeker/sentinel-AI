"""incident-difference.v1 and incident-similar.v1 (spec incident-page-evidence)."""

import uuid
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.incidents.comparison import incident_difference, similar_incidents
from sentinel.incidents.correlation import correlate_window
from sentinel.models import (
    DetectionDecision, Incident, IncidentTimelineEvent, TechnicalEvidence, TelemetryFeature, Workspace,
)
from sentinel.tests.helpers import bearer_token, create_superuser, seed_demo_service_map
from sentinel.tests.workspaces.test_workspaces import make_member
from sentinel.workspaces.scope import use_workspace


class EvidenceFixture(TestCase):
    def setUp(self):
        seed_demo_service_map()
        self.now = timezone.now().replace(second=0, microsecond=0) - timedelta(hours=2)

    def at(self, minute):
        return self.now + timedelta(minutes=minute)

    def history(self, service, before_minute, **fields):
        """Fourteen normal windows right before a minute, so deviations have a reference."""

        for step in range(1, 15):
            TelemetryFeature.objects.create(
                schema_version="features.v2", environment="local", service=service,
                window_start=self.at(before_minute - 5 * step), source_window_count=5, **fields,
            )

    def flag(self, service, minute, environment="local", **fields):
        feature = TelemetryFeature.objects.create(
            schema_version="features.v2", environment=environment, service=service, window_start=self.at(minute),
            source_window_count=5, **fields,
        )
        DetectionDecision.objects.create(
            feature=feature, environment=environment, service=service, detector_type="median_mad",
            detector_version="1.0.0", configuration_version="test.v1", is_anomaly=True, severity="warning", score=0.9,
        )

    def open_incident(self, service="orders-api", minute=0, environment="local", **fields):
        values = fields or {"latency_p95_ms": 920, "error_rate": 0.21}
        for offset in (0, 5):
            self.flag(service, minute + offset, environment=environment, **values)
        correlate_window(self.at(minute))
        return Incident.objects.filter(environment=environment, started_at=self.at(minute)).get()

    def record(self, minute, *, service="orders-api", kind="span", release="v1", code="http_request",
               severity="", duration=100.0, count=1, environment="local"):
        for index in range(count):
            TechnicalEvidence.objects.create(
                event_id=uuid.uuid4(), kind=kind, observed_at=self.at(minute) + timedelta(seconds=index),
                environment=environment, service=service, deployment_id=release, event_code=code,
                severity=severity, duration_ms=duration if kind == "span" else None,
            )


class IncidentDifferenceTests(EvidenceFixture):
    def seed_release_fault(self):
        incident = self.open_incident()
        self.record(-40, count=30)                                              # normal: v1, fast
        self.record(1, release="v2", duration=900.0, count=25)                  # incident: v2, slow
        self.record(2, count=5)                                                 # incident: v1, fast
        self.record(3, kind="log", release="v2", code="db_timeout", severity="error", count=8)
        return incident

    def test_ranks_the_new_release_and_the_new_error_code(self):
        incident = self.seed_release_fault()
        data = incident_difference(incident)
        self.assertEqual(data["schema_version"], "incident-difference.v1")
        self.assertTrue(data["retained"])
        self.assertIsNone(data["short_window"])
        self.assertEqual(data["incident_window"]["records"], 38)
        self.assertEqual(data["incident_window"]["bad"], 33)
        self.assertEqual(data["normal_window"]["records"], 30)
        self.assertEqual(
            [(row["dimension"], row["value"], row["incident_share"], row["normal_share"]) for row in data["rows"]],
            [("deployment_id", "v2", 1.0, 0.0), ("event_code", "db_timeout", 0.242, 0.0)],
        )
        self.assertEqual(data["rows"][0]["incident_count"], 33)

    def test_records_outside_the_services_windows_or_environment_change_nothing(self):
        incident = self.seed_release_fault()
        before = incident_difference(incident)
        self.record(1, service="inventory-api", release="v9", duration=5000.0, count=50)  # not a member
        self.record(30, release="v8", duration=5000.0, count=50)                         # after the window
        self.record(-90, release="v7", count=50)                                         # before normal
        self.record(1, release="v6", duration=5000.0, count=50, environment="staging")
        self.assertEqual(incident_difference(incident), before)

    def test_a_short_window_returns_no_rows_and_says_which(self):
        incident = self.open_incident()
        self.record(-40, count=10)
        self.record(1, release="v2", duration=900.0, count=25)
        data = incident_difference(incident)
        self.assertEqual(data["short_window"], "normal")
        self.assertEqual(data["rows"], [])

    def test_too_few_bad_records_returns_no_rows(self):
        incident = self.open_incident()
        self.record(-40, count=30)
        self.record(1, release="v2", duration=900.0, count=3)
        self.record(2, count=25)
        data = incident_difference(incident)
        self.assertIsNone(data["short_window"])
        self.assertEqual(data["rows"], [])

    def test_flagged_windows_before_the_incident_are_not_normal(self):
        incident = self.seed_release_fault()
        self.flag("orders-api", -30, latency_p95_ms=900)
        self.record(-28, release="v2", count=20)
        data = incident_difference(incident)
        self.assertEqual(data["normal_window"]["records"], 30)
        self.assertEqual(data["rows"][0]["normal_share"], 0.0)

    def test_an_incident_past_retention_says_so(self):
        incident = self.seed_release_fault()
        data = incident_difference(incident, now=incident.started_at + timedelta(days=4))
        self.assertFalse(data["retained"])
        self.assertIsNone(data["short_window"])
        self.assertEqual(data["rows"], [])


class SimilarIncidentTests(EvidenceFixture):
    def resolve(self, incident, minute, actor="system"):
        incident.status = Incident.Status.RESOLVED
        incident.resolved_at = self.at(minute)
        incident.save(update_fields=("status", "resolved_at"))
        event = "auto_resolved" if actor == "system" else "status_changed"
        IncidentTimelineEvent.objects.create(incident=incident, event_type=event, occurred_at=self.at(minute), actor=actor,
                                             details={} if actor == "system" else {"from": "open", "to": "resolved"})

    def test_lists_earlier_incidents_of_the_same_service_and_measurement(self):
        latency = {"latency_p95_ms": 120, "error_rate": 0.01, "queue_depth_max": 1}
        self.history("orders-api", -600, **latency)
        spike = {"latency_p95_ms": 920, "error_rate": 0.01, "queue_depth_max": 1}
        slow = self.open_incident(minute=-600, **spike)
        self.resolve(slow, -570)
        self.history("orders-api", -400, **latency)
        queue = self.open_incident(minute=-400, latency_p95_ms=120, error_rate=0.01, queue_depth_max=400)
        self.resolve(queue, -380, actor="1")
        self.history("orders-api", -300, **latency)
        manual = self.open_incident(minute=-300, **spike)
        self.resolve(manual, -260, actor="1")
        self.history("orders-api", 0, **latency)
        current = self.open_incident(minute=0, **spike)
        self.history("orders-api", 200, **latency)
        self.open_incident(minute=200, **spike)                                     # later: never listed
        self.open_incident(minute=-500, environment="production", **spike)              # other environment

        data = similar_incidents(current)
        self.assertEqual(data["schema_version"], "incident-similar.v1")
        self.assertEqual(data["lead_metric"], "latency_p95_ms")
        self.assertEqual([row["id"] for row in data["incidents"]], [str(manual.pk), str(slow.pk)])
        self.assertEqual([row["resolved_by"] for row in data["incidents"]], ["person", "system"])
        self.assertEqual(data["incidents"][1]["duration_minutes"], 30)
        self.assertNotIn(str(current.pk), [row["id"] for row in data["incidents"]])

    def test_without_history_the_root_service_alone_matches(self):
        first = self.open_incident(minute=-300)
        current = self.open_incident(minute=0)
        data = similar_incidents(current)
        self.assertIsNone(data["lead_metric"])
        self.assertEqual([(row["id"], row["status"], row["resolved_by"]) for row in data["incidents"]], [(str(first.pk), "open", None)])


class EvidenceEndpointTests(EvidenceFixture):
    def get(self, user, incident, path, **params):
        query = {"environment": "local", "service": "*", **params}
        return APIClient().get(f"/api/incidents/v1/{incident.pk}/{path}/", query,
                               **({"HTTP_AUTHORIZATION": bearer_token(user)} if user else {}))

    def test_both_endpoints_answer_in_the_incident_scope(self):
        incident = self.open_incident()
        admin = create_superuser()
        for path, version in (("difference", "incident-difference.v1"), ("similar", "incident-similar.v1")):
            response = self.get(admin, incident, path)
            self.assertEqual(response.status_code, 200, path)
            self.assertEqual(response.json()["schema_version"], version)
            # The demo workspace knows only "local", as incident detail does.
            self.assertEqual(self.get(admin, incident, path, environment="production").status_code, 400, path)
            self.assertEqual(self.get(admin, incident, path, service="inventory-api").status_code, 404, path)
            self.assertEqual(self.get(admin, incident, path, service="orders-api").status_code, 200, path)
            self.assertEqual(self.get(None, incident, path).status_code, 401, path)

    def test_another_workspace_or_environment_gets_404(self):
        incident = self.open_incident()
        acme = Workspace.objects.create(name="Acme", slug="acme")
        owner = make_member(acme, "owner@acme.test")
        with use_workspace(acme):
            own = Incident.objects.create(environment="production", root_service="orders-api", severity="warning",
                                          started_at=self.at(0), last_seen_at=self.at(5))
        for path in ("difference", "similar"):
            self.assertEqual(self.get(owner, incident, path).status_code, 404, path)
            self.assertEqual(self.get(owner, own, path, environment="production").status_code, 200, path)
            self.assertEqual(self.get(owner, own, path, environment="staging").status_code, 404, path)
