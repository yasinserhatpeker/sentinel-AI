import json
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from sentinel.tests.helpers import seed_demo_service_map
from sentinel.incidents.analysis import (
    DEVIATIONS_PER_DECISION, _free_provider_context, analysis_outdated, build_incident_context, call_external_llm,
    check_consistency,
)
from sentinel.models import DetectionDecision, Incident, IncidentAnalysis, IncidentMembership, TelemetryFeature


class GroundedContextTests(TestCase):
    def setUp(self):
        seed_demo_service_map()
        self.start = timezone.now().replace(second=0, microsecond=0) - timedelta(hours=1)
        self.start -= timedelta(minutes=self.start.minute % 5)

    def feature(self, service, minute, anomalous=False, **metrics):
        values = {"request_count": 30.0, "error_rate": 0.0, "latency_p95_ms": 30.0, "db_query_p95_ms": 5.0,
                  "cpu_average": 1.0, "memory_average_mb": 60.0}
        values.update(metrics)
        feature = TelemetryFeature.objects.create(
            schema_version="features.v2", environment="local", service=service,
            window_start=self.start + timedelta(minutes=minute), source_window_count=5, **values,
        )
        decision = DetectionDecision.objects.create(
            feature=feature, environment="local", service=service, detector_type="isolation_forest",
            detector_version="1.6.0", configuration_version="test", model_version="if-test",
            is_anomaly=anomalous, severity="warning" if anomalous else "normal", score=0.9 if anomalous else 0.1,
        )
        return decision

    def incident(self):
        # Normal day for both services, with small natural variation.
        for index in range(1, 20):
            self.feature("payments-api", -5 * index, latency_p95_ms=30.0 + index % 3, db_query_p95_ms=5.0 + index % 2)
            self.feature("orders-api", -5 * index, latency_p95_ms=40.0 + index % 3, db_query_p95_ms=5.0 + index % 2)
        # A missed fault window must not count as normal.
        self.feature("payments-api", -200, anomalous=True, latency_p95_ms=9000.0)
        incident = Incident.objects.create(
            environment="local", root_service="orders-api", severity="warning", started_at=self.start,
            last_seen_at=self.start + timedelta(minutes=10), correlation_version="incident-correlation.v3",
        )
        caller = self.feature("orders-api", 0, anomalous=True, latency_p95_ms=900.0)
        callee = self.feature("payments-api", 5, anomalous=True, latency_p95_ms=880.0, db_query_p95_ms=850.0)
        for decision in (caller, callee):
            IncidentMembership.objects.create(incident=incident, decision=decision, correlation_reason="test")
        return incident

    def test_context_lists_only_deviating_metrics_with_normal_onset_and_calls(self):
        context = build_incident_context(self.incident())
        self.assertEqual(context["schema_version"], "root-cause-context.v4")
        orders, payments = context["decisions"]
        self.assertEqual([row["metric"] for row in orders["deviations"]], ["latency_p95_ms"])
        self.assertEqual(orders["deviations"][0]["normal"], 41.0)
        self.assertEqual(orders["deviations"][0]["change"], 22.0)
        self.assertGreater(orders["deviations"][0]["score"], 3.5)
        self.assertEqual({row["metric"] for row in payments["deviations"]}, {"latency_p95_ms", "db_query_p95_ms"})
        self.assertLessEqual(len(payments["deviations"]), DEVIATIONS_PER_DECISION)
        self.assertEqual(context["onset_minutes"], {"orders-api": 0, "payments-api": 5})
        self.assertEqual(context["calls"], [["orders-api", "payments-api"]])

        provider, _ = _free_provider_context(context)
        self.assertEqual(provider["schema_version"], "root-cause-provider-context.v4")
        self.assertEqual(provider["onset_minutes"], {"service_1": 0, "service_2": 5})
        self.assertEqual(provider["calls"], [["service_1", "service_2"]])
        self.assertNotIn("metrics", provider["decisions"][0])
        body = json.dumps(provider)
        for private in ("orders-api", "payments-api", self.start.isoformat()[:16], "decision:"):
            self.assertNotIn(private, body)

    def test_harmless_or_small_changes_are_not_sent_and_do_not_set_onset(self):
        # The 2026-12-09 miss: the caller's memory fell and its CPU went from 1 % to 5 %, both
        # statistically unusual, and the model blamed it instead of the callee whose latency rose 15 times.
        for index in range(1, 20):
            self.feature("orders-api", -5 * index, cpu_average=1.0 + index % 3 * 0.1, memory_average_mb=82.0 + index % 2)
            self.feature("payments-api", -5 * index, latency_p95_ms=36.0 + index % 3)
        incident = Incident.objects.create(
            environment="local", root_service="orders-api", severity="warning", started_at=self.start,
            last_seen_at=self.start + timedelta(minutes=10), correlation_version="incident-correlation.v3",
        )
        noise = self.feature("orders-api", 0, anomalous=True, cpu_average=5.0, memory_average_mb=70.0)
        callee = self.feature("payments-api", 5, anomalous=True, latency_p95_ms=543.0)
        effect = self.feature("orders-api", 10, anomalous=True, failed_task_count=40.0, cpu_average=5.5)
        for decision in (noise, callee, effect):
            IncidentMembership.objects.create(incident=incident, decision=decision, correlation_reason="test")
        context = build_incident_context(incident)
        by_minute = {(row["service"], row["minutes_from_start"]): row["deviations"] for row in context["decisions"]}
        self.assertEqual(by_minute[("orders-api", 0)], [])
        self.assertEqual([row["metric"] for row in by_minute[("orders-api", 10)]], ["failed_task_count"])
        self.assertEqual(by_minute[("payments-api", 5)][0]["change"], 14.7)
        self.assertEqual(context["onset_minutes"], {"payments-api": 5, "orders-api": 10})

    def test_traffic_counts_in_both_directions(self):
        from sentinel.incidents.analysis import _meaningful

        self.assertTrue(_meaningful("request_count", 10.0, 30.0))
        self.assertTrue(_meaningful("request_count", 90.0, 30.0))
        self.assertFalse(_meaningful("request_count", 27.0, 30.0))
        self.assertFalse(_meaningful("memory_average_mb", 60.0, 80.0))
        self.assertFalse(_meaningful("latency_p95_ms", 86.0, 47.0))
        self.assertTrue(_meaningful("error_rate", 0.3, 0.0))

    def test_missing_history_is_marked_instead_of_hidden(self):
        incident = Incident.objects.create(
            environment="local", root_service="orders-api", severity="warning", started_at=self.start,
            last_seen_at=self.start, correlation_version="incident-correlation.v3",
        )
        decision = self.feature("orders-api", 0, anomalous=True, latency_p95_ms=900.0)
        IncidentMembership.objects.create(incident=incident, decision=decision, correlation_reason="test")
        deviations = build_incident_context(incident)["decisions"][0]["deviations"]
        self.assertTrue(deviations)
        self.assertTrue(all(row["normal"] is None and row["score"] is None for row in deviations))

    def test_old_contexts_without_deviations_keep_the_metric_map(self):
        provider, _ = _free_provider_context({
            "services": ["orders-api"], "evidence_ids": ["decision:1"],
            "decisions": [{"evidence_id": "decision:1", "service": "orders-api", "severity": "warning",
                           "detector_type": "isolation_forest", "metrics": {"latency_p95_ms": 900}}],
        })
        self.assertEqual(provider["decisions"][0]["metrics"], {"latency_p95_ms": 900})
        self.assertEqual((provider["onset_minutes"], provider["calls"]), ({}, []))

    def test_analysis_is_outdated_once_the_incident_gains_a_window(self):
        incident = self.incident()
        context = build_incident_context(incident)
        self.assertEqual(context["membership_count"], 2)
        analysis = IncidentAnalysis(incident=incident, context=context)
        self.assertFalse(analysis_outdated(analysis, incident))
        later = self.feature("payments-api", 10, anomalous=True, latency_p95_ms=700.0)
        IncidentMembership.objects.create(incident=incident, decision=later, correlation_reason="test")
        self.assertTrue(analysis_outdated(analysis, incident))

    def test_older_contexts_are_outdated_only_when_a_new_service_joined(self):
        incident = self.incident()
        same = IncidentAnalysis(incident=incident, context={"services": ["orders-api", "payments-api"]})
        self.assertFalse(analysis_outdated(same, incident))
        fewer = IncidentAnalysis(incident=incident, context={"services": ["orders-api"]})
        self.assertTrue(analysis_outdated(fewer, incident))
        self.assertFalse(analysis_outdated(IncidentAnalysis(incident=incident, context={"language": "tr"}), incident))


class ConsistencyTests(TestCase):
    provider = {
        "services": ["service_1", "service_2"],
        "decisions": [{"evidence_id": "e1", "service": "service_1"}, {"evidence_id": "e2", "service": "service_2"}],
    }

    def result(self, **changes):
        base = {"probable_root_cause": "service_2 database slowed down", "evidence_ids": ["e2"],
                "next_steps": ["Check slow queries on service_2"], "root_service": "service_2"}
        base.update(changes)
        return base

    def test_root_service_needs_its_own_cited_evidence(self):
        check_consistency(self.result(), self.provider)
        with self.assertRaisesMessage(ValueError, "analysis_output_invalid"):
            check_consistency(self.result(evidence_ids=["e1"]), self.provider)

    def test_text_naming_a_service_outside_the_incident_fails(self):
        with self.assertRaisesMessage(ValueError, "analysis_output_invalid"):
            check_consistency(self.result(next_steps=["Check failed tasks on service_7"]), self.provider)
        with self.assertRaisesMessage(ValueError, "analysis_output_invalid"):
            check_consistency(self.result(probable_root_cause="Service_9 is down"), self.provider)

    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    @patch.dict("os.environ", {"INCIDENT_LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "test-only", "INCIDENT_LLM_MODEL": "gemini-3.1-flash-lite"})
    def test_inconsistent_first_answer_is_asked_again_and_prompt_explains_the_grounding(self, urlopen):
        context = {
            "services": ["orders-api", "payments-api"], "technical_evidence": [], "deployment_references": [],
            "decisions": [{"evidence_id": f"decision:{index}", "service": service, "severity": "warning",
                           "detector_type": "isolation_forest", "minutes_from_start": 0, "deviations": []}
                          for index, service in enumerate(("orders-api", "payments-api"), 1)],
            "evidence_ids": ["decision:1", "decision:2"],
        }
        uncited = {"probable_root_cause": "service_2", "confidence": .5, "evidence_ids": ["e1"],
                   "alternative_hypotheses": [], "next_steps": [], "root_service": "service_2"}
        cited = {**uncited, "evidence_ids": ["e2"]}

        def answer(payload):
            return json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(payload)}]}}]}).encode()

        urlopen.return_value.__enter__.return_value.read.side_effect = [answer(uncited), answer(cited)]
        _, result = call_external_llm(context)
        self.assertEqual((urlopen.call_count, result["root_service"], result["prompt_version"]), (2, "payments-api", "root-cause-prompt.v7"))
        prompt = json.loads(urlopen.call_args.args[0].data)["contents"][0]["parts"][0]["text"]
        for phrase in ("onset_minutes", "calls lists [caller, callee]", "Those are effects", "Latency is a valid root signal", "Fast failures",
                       "database query time: slow queries", "Cite at least one evidence ID of root_service"):
            self.assertIn(phrase, prompt)
