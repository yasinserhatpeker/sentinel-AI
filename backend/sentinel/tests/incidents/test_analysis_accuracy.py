import io
from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from sentinel.management.commands.show_analysis_accuracy import score_experiments, unmatched_incidents
from sentinel.models import (
    DetectionDecision, FaultExperiment, Incident, IncidentAnalysis, IncidentMembership, TelemetryFeature,
)
from sentinel.tests.helpers import create_superuser


class AccuracyFixtures(TestCase):
    def setUp(self):
        self.user = create_superuser()
        self.now = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=3)

    def experiment(self, service, fault_type, minute):
        started = self.now + timedelta(minutes=minute)
        return FaultExperiment.objects.create(
            service=service, fault_type=fault_type, status=FaultExperiment.Status.COMPLETED,
            duration_seconds=360, seed=1, created_by=self.user,
            started_at=started, expires_at=started + timedelta(minutes=6), stopped_at=started + timedelta(minutes=6),
        )

    def incident(self, root, *members):
        incident = Incident.objects.create(
            environment="local", root_service=root, severity="warning",
            started_at=self.now, last_seen_at=self.now, correlation_version="incident-correlation.v3",
        )
        for service, minute in members:
            feature = TelemetryFeature.objects.create(
                schema_version="features.v2", environment="local", service=service,
                window_start=self.now + timedelta(minutes=minute), source_window_count=5,
            )
            decision = DetectionDecision.objects.create(
                feature=feature, environment="local", service=service, detector_type="isolation_forest",
                detector_version="1.6.0", configuration_version="test", model_version="if-test",
                is_anomaly=True, severity="warning", score=0.9,
            )
            IncidentMembership.objects.create(incident=incident, decision=decision, correlation_reason="test")
        return incident

    def analysis(self, incident, root_service=None):
        result = {"probable_root_cause": "x", "confidence": 0.5, "evidence_ids": [], "alternative_hypotheses": [], "next_steps": []}
        if root_service:
            result["root_service"] = root_service
        return IncidentAnalysis.objects.create(
            incident=incident, requested_by=self.user, status=IncidentAnalysis.Status.COMPLETE, result=result, completed_at=timezone.now(),
        )


class AnalysisAccuracyTests(AccuracyFixtures):
    def test_scores_incident_and_suggestion_roots_and_keeps_shared_incidents_unscored(self):
        self.experiment("payments-api", "high_latency", 0)
        self.experiment("orders-api", "cpu_spike", 30)
        self.experiment("inventory-api", "database_slowdown", 60)
        self.experiment("notifications-api", "error_burst", 70)
        self.experiment("reporting-worker", "task_failure", 100)
        own = self.incident("payments-api", ("payments-api", 0), ("payments-api", 5))
        self.analysis(own, "payments-api")
        wrong = self.incident("payments-api", ("orders-api", 30), ("orders-api", 35))
        self.analysis(wrong, "payments-api")
        shared = self.incident("inventory-api", ("inventory-api", 60), ("notifications-api", 70))
        self.analysis(shared, "inventory-api")
        # reporting-worker never joined an incident.

        scored = score_experiments(FaultExperiment.objects.order_by("started_at"))
        rows = scored["rows"]
        self.assertEqual((rows["high_latency"]["incident"], rows["high_latency"]["root"], rows["high_latency"]["suggestion"]), (1, 1, 1))
        self.assertEqual((rows["cpu_spike"]["root"], rows["cpu_spike"]["suggestion"], rows["cpu_spike"]["suggestion_scored"]), (0, 0, 1))
        self.assertEqual((rows["database_slowdown"]["root"], rows["database_slowdown"]["suggestion_scored"]), (1, 0))
        self.assertEqual(rows["error_burst"]["root"], 0)
        self.assertEqual((rows["task_failure"]["runs"], rows["task_failure"]["incident"]), (1, 0))
        self.assertEqual((scored["shared_incidents"], scored["shared_experiments"], scored["unscorable"]), (1, 2, 2))
        # The built-in finding is recomputed from the members, not copied from the stored root:
        # the cpu_spike incident is stored under payments-api but its only member is orders-api.
        self.assertEqual((rows["high_latency"]["finding"], rows["high_latency"]["finding_scored"]), (1, 1))
        self.assertEqual((rows["cpu_spike"]["finding"], rows["cpu_spike"]["finding_scored"]), (1, 1))
        self.assertEqual(rows["database_slowdown"]["finding_scored"], 0, "shared incidents stay unscored")
        # A false alarm on a service nobody touched opens an incident that matches no experiment.
        noise = self.incident("orders-api", ("orders-api", 120))
        start, end = self.now - timedelta(minutes=5), self.now + timedelta(hours=3)
        self.assertEqual(unmatched_incidents(start, end, scored["matched_incidents"]), 1)
        self.assertNotIn(noise.pk, scored["matched_incidents"])

    def test_older_analysis_without_root_service_is_unscorable_not_parsed_from_text(self):
        self.experiment("payments-api", "high_latency", 0)
        incident = self.incident("payments-api", ("payments-api", 0))
        analysis = self.analysis(incident)
        analysis.result["probable_root_cause"] = "payments-api is slow"
        analysis.save()
        scored = score_experiments(FaultExperiment.objects.all())
        self.assertEqual(scored["rows"]["high_latency"]["suggestion_scored"], 0)
        self.assertEqual(scored["unscorable"], 1)

    def test_command_reports_turkish_by_default_and_never_calls_the_provider(self):
        self.experiment("payments-api", "high_latency", 0)
        self.analysis(self.incident("payments-api", ("payments-api", 0)), "payments-api")
        start = (self.now - timedelta(minutes=5)).isoformat()
        end = (self.now + timedelta(hours=2)).isoformat()
        output = io.StringIO()
        with patch("sentinel.incidents.analysis.call_external_llm") as provider:
            call_command("show_analysis_accuracy", "--start", start, "--end", end, stdout=output)
            call_command("show_analysis_accuracy", "--start", start, "--end", end, "--lang", "en", stdout=output)
        provider.assert_not_called()
        text = output.getvalue()
        self.assertRegex(text, r"Yüksek gecikme\s+1\s+1/1 \(%100,0\)\s+1/1 \(%100,0\)\s+1/1 \(%100,0\)")
        self.assertRegex(text, r"High latency\s+1\s+1/1 \(100.0%\)\s+1/1 \(100.0%\)\s+1/1 \(100.0%\)")
        self.assertIn("Puanlanamayan öneri: 0", text)
        self.assertIn("Arızası olmayan olay: 0", text)
        self.assertIn("Incidents without a fault: 0", text)

    def test_empty_range_and_reversed_range(self):
        output = io.StringIO()
        call_command("show_analysis_accuracy", "--start", "2026-01-01T00:00:00Z", "--end", "2026-01-02T00:00:00Z", stdout=output)
        self.assertIn("Bu aralıkta tamamlanmış arıza deneyi yok.", output.getvalue())
        with self.assertRaisesMessage(CommandError, "start_must_be_before_end"):
            call_command("show_analysis_accuracy", "--start", "2026-01-02T00:00:00Z", "--end", "2026-01-01T00:00:00Z")


class CompareAnalysisContextTests(AccuracyFixtures):
    def range(self):
        return ["--start", (self.now - timedelta(minutes=5)).isoformat(), "--end", (self.now + timedelta(hours=3)).isoformat()]

    def test_refuses_without_explicit_confirmation_or_over_the_cap(self):
        with self.assertRaisesMessage(CommandError, "confirm_external_calls_required"):
            call_command("compare_analysis_context", *self.range())
        with self.assertRaisesMessage(CommandError, "limit must be between 1 and 30"):
            call_command("compare_analysis_context", *self.range(), "--limit", "31", "--confirm-external-calls")

    def test_asks_raw_and_grounded_for_single_fault_incidents_only_and_writes_nothing(self):
        self.experiment("payments-api", "high_latency", 0)
        self.experiment("inventory-api", "database_slowdown", 60)
        self.experiment("notifications-api", "error_burst", 70)
        self.incident("payments-api", ("payments-api", 0))
        self.incident("inventory-api", ("inventory-api", 60), ("notifications-api", 70))
        contexts = []

        def provider(context, language):
            contexts.append(context)
            if "onset_minutes" in context:
                return "gemini:test", {"root_service": "payments-api"}
            raise ValueError("analysis_output_invalid")

        output = io.StringIO()
        with patch("sentinel.management.commands.compare_analysis_context.call_external_llm", side_effect=provider):
            call_command("compare_analysis_context", *self.range(), "--pause", "0", "--confirm-external-calls", stdout=output)
        self.assertEqual(len(contexts), 2, "the shared incident is not asked about")
        raw, grounded = contexts
        self.assertNotIn("deviations", raw["decisions"][0])
        self.assertIn("deviations", grounded["decisions"][0])
        text = output.getvalue()
        self.assertIn("ham: hata (analysis_output_invalid)", text)
        self.assertIn("zengin: ✓ payments-api", text)
        self.assertRegex(text, r"Zengin bağlam\s+1/1 \(%100,0\)\s+0/1 \(%0,0\)")
        self.assertRegex(text, r"Ham bağlam\s+0/1 \(%0,0\)\s+1/1 \(%100,0\)")
        self.assertEqual(IncidentAnalysis.objects.count(), 0)

    def test_busy_provider_is_asked_again_instead_of_counted_wrong(self):
        from sentinel.incidents.analysis import TransientProviderError

        self.experiment("payments-api", "high_latency", 0)
        self.incident("payments-api", ("payments-api", 0))
        answers = iter([TransientProviderError("analysis_provider_unavailable"), ("gemini:test", {"root_service": "payments-api"}),
                        ("gemini:test", {"root_service": "payments-api"})])

        def provider(context, language):
            answer = next(answers)
            if isinstance(answer, Exception):
                raise answer
            return answer

        output = io.StringIO()
        with patch("sentinel.management.commands.compare_analysis_context.call_external_llm", side_effect=provider), \
                patch("sentinel.management.commands.compare_analysis_context.time.sleep") as sleep:
            call_command("compare_analysis_context", *self.range(), "--pause", "0", "--confirm-external-calls", stdout=output)
        self.assertIn("ham: ✓ payments-api", output.getvalue())
        sleep.assert_any_call(15)
