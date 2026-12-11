"""Active-model precedence, two-window confirmation and automatic resolution."""

import json
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from sentinel.tests.helpers import seed_demo_service_map
from sentinel.incidents.correlation import correlate_window, resolve_quiet_incidents, transition_incident
from sentinel.models import DetectionDecision, Incident, IncidentMembership, IncidentTimelineEvent, TelemetryFeature


class IncidentNoiseTests(TestCase):
    def setUp(self):
        seed_demo_service_map()
        self.now = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=3)

    def at(self, minute):
        return self.now + timedelta(minutes=minute)

    def decision(self, service, minute, *, detector="median_mad", anomaly=True, environment="local"):
        feature, _ = TelemetryFeature.objects.get_or_create(
            schema_version="features.v2", environment=environment, service=service, window_start=self.at(minute),
            defaults={"source_window_count": 5, "latency_p95_ms": 920, "error_rate": 0.21},
        )
        return DetectionDecision.objects.create(
            feature=feature, environment=environment, service=service, detector_type=detector,
            detector_version="1.0.0", configuration_version="test.v1",
            model_version="if-test" if detector == "isolation_forest" else "",
            is_anomaly=anomaly, severity="warning" if anomaly else "normal", score=0.9 if anomaly else 0.1,
        )

    def normal(self, service, *minutes, detector="median_mad"):
        for minute in minutes:
            self.decision(service, minute, detector=detector, anomaly=False)

    def correlate(self, *minutes):
        return sum(correlate_window(self.at(minute)) for minute in minutes)

    def test_active_model_decision_overrules_baseline_anomaly_of_the_same_window(self):
        for minute in (0, 5):
            self.decision("orders-api", minute, detector="median_mad")
            self.decision("orders-api", minute, detector="isolation_forest", anomaly=False)
        self.assertEqual(self.correlate(0, 5), 0)
        self.assertFalse(Incident.objects.exists())
        self.assertEqual(DetectionDecision.objects.filter(is_anomaly=True).count(), 2, "decisions stay stored")

    def test_baselines_still_count_without_an_active_model_decision(self):
        self.decision("orders-api", 0, detector="median_mad")
        self.decision("orders-api", 5, detector="static_threshold")
        self.assertEqual(self.correlate(0, 5), 2)
        incident = Incident.objects.get()
        self.assertEqual(
            set(incident.memberships.values_list("decision__detector_type", flat=True)), {"median_mad", "static_threshold"},
        )

    def test_single_anomalous_window_opens_nothing(self):
        self.decision("orders-api", 0)
        self.normal("orders-api", 5)
        self.assertEqual(self.correlate(0, 5), 0)
        self.assertFalse(Incident.objects.exists())

    def test_two_adjacent_windows_open_one_incident_in_any_delivery_order(self):
        first = self.decision("orders-api", 0)
        second = self.decision("orders-api", 5)
        self.assertEqual(self.correlate(5, 0, 5, 0), 2)
        incident = Incident.objects.get()
        self.assertEqual((incident.started_at, incident.last_seen_at), (self.at(0), self.at(5)))
        self.assertEqual(set(incident.memberships.values_list("decision_id", flat=True)), {first.pk, second.pk})
        self.assertEqual(incident.correlation_version, "incident-correlation.v4")
        opened = incident.timeline.get(event_type="opened")
        self.assertEqual(opened.details["rule"], "two_adjacent_windows")
        self.assertEqual(opened.occurred_at, self.at(0))

    def test_related_anomaly_joins_an_open_incident_without_confirmation(self):
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.decision("payments-api", 10)
        self.decision("orders-api", 20)
        self.assertEqual(self.correlate(0, 5, 10, 20), 4)
        incident = Incident.objects.get()
        self.assertEqual(incident.memberships.count(), 4)
        self.assertEqual(incident.last_seen_at, self.at(20))

    def test_three_normal_windows_resolve_an_open_incident_once(self):
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.decision("payments-api", 10)
        self.correlate(0, 5, 10)
        # Both services count from the incident's last anomaly (payments-api at minute 10).
        self.normal("orders-api", 10, 15, 20, 25)
        self.normal("payments-api", 15, 20)
        self.assertEqual(resolve_quiet_incidents(), 0, "payments-api has two normal windows only")
        self.normal("payments-api", 25)
        self.assertEqual(resolve_quiet_incidents(), 1)
        self.assertEqual(resolve_quiet_incidents(), 0)
        incident = Incident.objects.get()
        self.assertEqual((incident.status, incident.resolved_at), ("resolved", self.at(30)))
        event = IncidentTimelineEvent.objects.get(incident=incident, event_type="auto_resolved")
        self.assertEqual((event.actor, event.occurred_at), ("system", self.at(30)))
        self.assertEqual(event.details["rule"], "three_normal_windows")
        self.assertEqual(event.details["services"], ["orders-api", "payments-api"])
        self.assertEqual(len(event.details["windows"][1]["decision_ids"]), 3)

    def test_gap_anomaly_and_investigating_keep_incidents_open(self):
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.correlate(0)
        self.normal("orders-api", 10, 20, 25)
        self.assertEqual(resolve_quiet_incidents(), 0, "the 15-minute window is missing")
        self.decision("orders-api", 30, detector="static_threshold")
        self.decision("orders-api", 30, detector="isolation_forest", anomaly=False)
        self.normal("orders-api", 35)
        self.assertEqual(resolve_quiet_incidents(), 1, "a run after the gap counts; the model overrules the baseline")

        self.decision("inventory-api", 0)
        self.decision("inventory-api", 5)
        self.correlate(0)
        self.decision("inventory-api", 15)
        self.normal("inventory-api", 10, 20, 25)
        self.assertEqual(resolve_quiet_incidents(), 0, "an anomaly breaks the run")
        investigating = Incident.objects.get(root_service="inventory-api")
        transition_incident(investigating, "investigating", "operator-1")
        self.normal("inventory-api", 30, 35, 40)
        self.assertEqual(resolve_quiet_incidents(), 0)
        investigating.refresh_from_db()
        self.assertEqual(investigating.status, "investigating")

    def test_quiet_run_is_searched_within_a_day_of_the_last_anomaly(self):
        self.now -= timedelta(days=2)
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.correlate(0)
        self.normal("orders-api", *(24 * 60 + offset for offset in (10, 15, 20)))
        self.assertEqual(resolve_quiet_incidents(), 0)
        self.normal("orders-api", 23 * 60, 23 * 60 + 5, 23 * 60 + 10)
        self.assertEqual(resolve_quiet_incidents(), 1)

    def test_noise_report_replays_both_rules_and_writes_nothing(self):
        self.decision("orders-api", 0)
        self.normal("orders-api", 5, 10, 15)
        self.decision("payments-api", 30)
        self.decision("payments-api", 30, detector="isolation_forest", anomaly=False)
        self.decision("inventory-api", 60)
        self.decision("inventory-api", 65)
        self.normal("inventory-api", 70, 75, 80)
        before = (Incident.objects.count(), IncidentMembership.objects.count(), IncidentTimelineEvent.objects.count())
        out = StringIO()
        call_command("incident_noise_report", "--hours", "5", "--environment", "local", stdout=out)
        report = json.loads(out.getvalue())
        self.assertEqual(before, (Incident.objects.count(), IncidentMembership.objects.count(), IncidentTimelineEvent.objects.count()))
        self.assertEqual(report["incidents_opened"], {"v1": 3, "v2": 1})
        self.assertEqual(report["incidents_resolved"], {"v1": 0, "v2": 1})
        self.assertEqual(report["ignored_windows"], {"active_model_precedence": 1, "unconfirmed": 1})
