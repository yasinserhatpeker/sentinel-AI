"""Correlation v4: root follows the evidence, sustained dependencies, single critical windows."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from sentinel.tests.helpers import seed_demo_service_map
from sentinel.detection.benchmarks.rcaeval_llm import rule_root
from sentinel.incidents.correlation import correlate_window
from sentinel.incidents.root_cause_engine import choose_root
from sentinel.models import DetectionDecision, Incident, TelemetryFeature

NORMAL = {"latency_p95_ms": 100.0, "error_rate": 0.01, "cpu_average": 20.0}


class CorrelationV4Tests(TestCase):
    def setUp(self):
        seed_demo_service_map()
        self.now = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=3)

    def at(self, minute):
        return self.now + timedelta(minutes=minute)

    def history(self, *services):
        """Twenty normal windows in the hour before, with a little spread."""

        for service in services:
            for index in range(20):
                TelemetryFeature.objects.create(
                    schema_version="features.v2", environment="local", service=service,
                    window_start=self.at(-100 + index * 5), source_window_count=5,
                    latency_p95_ms=100.0 + index % 5, error_rate=0.01 + (index % 3) / 1000, cpu_average=20.0 + index % 4,
                )

    def decision(self, service, minute, *, severity="warning", **metrics):
        feature = TelemetryFeature.objects.create(
            schema_version="features.v2", environment="local", service=service, window_start=self.at(minute),
            source_window_count=5, **{**NORMAL, **metrics},
        )
        return DetectionDecision.objects.create(
            feature=feature, environment="local", service=service, detector_type="isolation_forest",
            detector_version="1.0.0", configuration_version="test.v1", model_version="if-test",
            is_anomaly=True, severity=severity, score=0.9,
        )

    def correlate(self, *minutes):
        return sum(correlate_window(self.at(minute)) for minute in minutes)

    def test_single_critical_window_opens_an_incident_and_a_warning_does_not(self):
        self.decision("orders-api", 0)
        self.assertEqual(self.correlate(0), 0)
        self.assertFalse(Incident.objects.exists())
        critical = self.decision("inventory-api", 30, severity="critical")
        self.assertEqual(self.correlate(30), 1)
        incident = Incident.objects.get()
        self.assertEqual(incident.root_service, "inventory-api")
        self.assertEqual(incident.correlation_version, "incident-correlation.v4")
        opened = incident.timeline.get(event_type="opened")
        self.assertEqual(opened.details, {"decision_id": str(critical.pk), "rule": "single_critical_window"})
        self.assertEqual(incident.memberships.get().correlation_reason, "single_critical_window")

    def test_lone_warning_member_does_not_absorb_a_neighbours_new_fault(self):
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.decision("payments-api", 10)
        self.correlate(0, 5, 10)
        first = Incident.objects.get()
        self.assertTrue(first.memberships.filter(decision__service="payments-api").exists())
        # inventory-api depends on payments-api only, whose one warning is not sustained.
        self.decision("inventory-api", 15, severity="critical")
        self.correlate(15)
        self.assertEqual(Incident.objects.count(), 2)
        second = Incident.objects.exclude(pk=first.pk).get()
        self.assertEqual(second.root_service, "inventory-api")
        self.assertFalse(first.memberships.filter(decision__service="inventory-api").exists())

    def test_critical_member_still_takes_its_dependency(self):
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.decision("payments-api", 10, severity="critical")
        self.decision("inventory-api", 15)
        self.correlate(0, 5, 10, 15)
        incident = Incident.objects.get()
        self.assertEqual(incident.memberships.get(decision__service="inventory-api").correlation_reason, "active_dependency")

    def test_root_moves_to_the_member_whose_own_signals_changed_first(self):
        self.history("orders-api", "payments-api")
        # orders-api is flagged first but its own signals stay at normal; payments-api's latency rose.
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        changed = self.decision("payments-api", 5, severity="critical", latency_p95_ms=900.0)
        self.correlate(0, 5)
        incident = Incident.objects.get()
        self.assertEqual(incident.root_service, "payments-api")
        moved = incident.timeline.get(event_type="root_changed")
        self.assertEqual(moved.details["from"], "orders-api")
        self.assertEqual(moved.details["to"], "payments-api")
        self.assertEqual(moved.details["rule"], "earliest_meaningful_deviation")
        self.assertEqual(moved.details["decision_ids"], [str(changed.pk)])

    def test_root_stays_without_measured_evidence(self):
        # No normal history: no member has a meaningful deviation, so the opening root stays.
        self.decision("orders-api", 0)
        self.decision("orders-api", 5)
        self.decision("payments-api", 5, severity="critical", latency_p95_ms=900.0)
        self.correlate(0, 5)
        incident = Incident.objects.get()
        self.assertEqual(incident.root_service, "orders-api")
        self.assertFalse(incident.timeline.filter(event_type="root_changed").exists())

    def test_rule_prefers_earliest_onset_then_largest_change(self):
        deviations = {
            "orders-api": [{"change": 1.6, "score": 5.0}],
            "payments-api": [{"change": 9.0, "score": 20.0}],
            "inventory-api": [{"change": 30.0, "score": 40.0}],
        }
        self.assertEqual(choose_root({"orders-api": 0, "payments-api": 0, "inventory-api": 5}, deviations), "payments-api")
        self.assertIsNone(choose_root({}, deviations))
        self.assertEqual(choose_root({"orders-api": 0}, {}), "orders-api", "a service without rows still ranks")
        context = {
            "onset_minutes": {"orders-api": 0, "payments-api": 0},
            "decisions": [
                {"service": "orders-api", "deviations": [{"change": 1.6, "score": 5.0}]},
                {"service": "payments-api", "deviations": [{"change": None, "score": 7.0}]},
            ],
        }
        self.assertEqual(rule_root(context), "orders-api", "the benchmark uses the same rule")
