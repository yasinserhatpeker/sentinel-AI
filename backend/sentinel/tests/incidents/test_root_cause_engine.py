"""Built-in finding: deterministic, cited, plain text, and no external call by default."""

from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from sentinel.incidents.analysis import complete_analysis
from sentinel.incidents.correlation import correlate_window
from sentinel.incidents.root_cause_engine import ENGINE_VERSION, METRICS, incident_finding
from sentinel.models import DetectionDecision, Incident, IncidentAnalysis, TelemetryFeature
from sentinel.tests.helpers import bearer_token, create_superuser


def deviation(metric, value, normal, score=8.0):
    return {"metric": metric, "value": value, "normal": normal, "change": round(value / normal, 1) if normal else None, "score": score}


def context(**extra):
    base = {
        "services": ["inventory-api", "orders-api", "payments-api"],
        "decisions": [
            {"evidence_id": "decision:o1", "service": "orders-api", "minutes_from_start": 0,
             "deviations": [deviation("latency_p95_ms", 300.0, 120.0)]},
            {"evidence_id": "decision:i1", "service": "inventory-api", "minutes_from_start": 0,
             "deviations": [deviation("db_query_p95_ms", 340.0, 12.0, 30.0), deviation("latency_p95_ms", 900.0, 90.0)]},
            {"evidence_id": "decision:i2", "service": "inventory-api", "minutes_from_start": 5,
             "deviations": [deviation("db_query_p95_ms", 410.0, 12.0)]},
            {"evidence_id": "decision:p1", "service": "payments-api", "minutes_from_start": 5,
             "deviations": [deviation("error_rate", 0.21, 0.01)]},
        ],
        "deployments": [],
    }
    base.update(extra)
    return base


class FindingTests(TestCase):
    def test_no_built_in_step_asks_for_logs_or_traces(self):
        # Spec incident-signal-consistency AC6: steps point at what Sentinel measured, not at log text it never read.
        for metric, entry in METRICS.items():
            for language in ("tr", "en"):
                text = entry["check"][language].lower()
                for word in ("kayıt", "log", "trace", "iz "):
                    self.assertNotIn(word, text, f"{metric}/{language}")

    def test_a_signal_that_leaves_zero_leads_the_finding(self):
        # Spec incident-signal-consistency: failed jobs 0 -> 120 has no ratio but is the clearest change.
        finding = incident_finding({
            "services": ["reporting-worker"],
            "decisions": [{"evidence_id": "decision:r1", "service": "reporting-worker", "minutes_from_start": 0,
                           "deviations": [deviation("request_count", 130.0, 30.0), deviation("failed_task_count", 120.0, 0.0)]}],
            "deployments": [],
        })
        self.assertEqual(finding["lead_metric"], "failed_task_count")
        self.assertTrue(finding["probable_root_cause"].startswith("reporting-worker servisinde başarısız iş sayısı normalde 0 iken 120 oldu."))
        self.assertNotIn("kayıt", " ".join(finding["next_steps"]))

    def test_root_reason_checks_and_effects_in_turkish(self):
        finding = incident_finding(context())
        self.assertEqual(finding["root_service"], "inventory-api", "same onset as orders-api, far larger change")
        self.assertEqual(
            finding["probable_root_cause"],
            "inventory-api servisinde veri tabanı sorgu süresi normalde 12 ms iken 410 ms oldu (normalin 34 katı). "
            "Bu değişim olayın başında görüldü.",
        )
        self.assertEqual(finding["next_steps"], [
            "inventory-api servisinin yavaş sorgularını ve veri tabanı bağlantı havuzunu kontrol edin.",
            "inventory-api servisinin yavaş çalışan uç noktalarını ve yaptığı çağrıları inceleyin.",
            "orders-api ve payments-api bu sorundan etkilenmiş görünüyor. Sorun giderilince bu servislerin de düzeldiğini kontrol edin.",
        ])
        self.assertEqual(finding["evidence_ids"], ["decision:i1"])
        self.assertEqual(finding["alternative_hypotheses"], [
            "orders-api servisinde de yanıt süresi normalde 120 ms iken 300 ms oldu.",
            "payments-api servisinde de hata oranı normalde %1 iken %21 oldu.",
        ])
        self.assertEqual((finding["confidence_band"], finding["confidence"]), ("medium", 0.6))
        self.assertEqual(finding["engine_version"], ENGINE_VERSION)
        self.assertEqual(incident_finding(context()), finding, "the same incident always gives the same finding")

    def test_english_text_and_earliest_onset_wins(self):
        data = context()
        data["decisions"][0]["minutes_from_start"] = 10  # orders-api changes last
        data["decisions"][1]["minutes_from_start"] = 0
        data["decisions"][3]["minutes_from_start"] = 5
        finding = incident_finding(data, "en")
        self.assertEqual(finding["root_service"], "inventory-api")
        self.assertTrue(finding["probable_root_cause"].startswith(
            "The database query time of inventory-api went from a normal 12 ms to 410 ms (34× normal)."))
        self.assertTrue(finding["probable_root_cause"].endswith("This change started before the other services."))
        self.assertEqual(finding["confidence_band"], "high")
        self.assertIn("Check the slow queries and the database connection pool of inventory-api.", finding["next_steps"])
        single = incident_finding({**data, "services": ["inventory-api", "orders-api"],
                                   "decisions": data["decisions"][:3]}, "en")
        self.assertEqual(single["next_steps"][-1],
                         "orders-api looks affected by this problem. Once it is fixed, check that it recovers too.")

    def test_a_release_before_the_start_is_the_first_step_and_is_cited(self):
        finding = incident_finding(context(deployments=[
            {"evidence_id": "deployment:d1", "service": "inventory-api", "relation": "member",
             "deployment_id": "v42", "minutes_before_start": 7},
            {"evidence_id": "deployment:d2", "service": "orders-api", "relation": "member",
             "deployment_id": "v9", "minutes_before_start": 3},
        ]))
        self.assertEqual(finding["next_steps"][0],
                         "inventory-api servisine olaydan 7 dakika önce v42 sürümü yayınlandı. Bu sürümdeki değişiklikleri kontrol edin.")
        self.assertIn("deployment:d1", finding["evidence_ids"])
        self.assertNotIn("deployment:d2", finding["evidence_ids"], "only the root service's release is a lead")

    def test_without_history_the_finding_says_so_with_low_confidence(self):
        data = context()
        for row in data["decisions"]:
            row["deviations"] = [{"metric": "latency_p95_ms", "value": 900.0, "normal": None, "change": None, "score": None}]
        finding = incident_finding(data)
        self.assertEqual(finding["root_service"], "orders-api", "the earliest flagged member stands")
        self.assertIn("yeterli geçmiş ölçüm yok", finding["probable_root_cause"])
        self.assertEqual(finding["confidence_band"], "low")
        self.assertEqual(finding["evidence_ids"], ["decision:o1"])
        self.assertEqual(finding["alternative_hypotheses"], [])
        self.assertEqual(finding["next_steps"][0], "Önce orders-api servisinin bu olaydaki ölçümlerine bakın.")

    def test_no_members_gives_no_finding(self):
        self.assertIsNone(incident_finding({"services": [], "decisions": []}))


class ExternalSwitchTests(TestCase):
    def setUp(self):
        self.now = timezone.now().replace(minute=0, second=0, microsecond=0)
        self.client = APIClient()
        self.admin = create_superuser()
        for minute in (0, 5):
            feature = TelemetryFeature.objects.create(
                schema_version="features.v2", environment="local", service="orders-api",
                window_start=self.now + timedelta(minutes=minute), source_window_count=5, latency_p95_ms=920, error_rate=0.21,
            )
            DetectionDecision.objects.create(
                feature=feature, environment="local", service="orders-api", detector_type="isolation_forest",
                detector_version="1.0.0", configuration_version="test.v1", model_version="if-test",
                is_anomaly=True, severity="warning", score=0.9,
            )
        correlate_window(self.now)
        self.incident = Incident.objects.get()
        self.auth = {"HTTP_AUTHORIZATION": bearer_token(self.admin)}

    @patch.dict("os.environ", {"INCIDENT_LLM_ENABLED": "", "INCIDENT_LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "test-only"})
    @patch("sentinel.incidents.analysis.urllib.request.urlopen")
    def test_off_by_default_every_incident_has_a_finding_and_nothing_leaves(self, urlopen):
        response = self.client.get(f"/api/incidents/v1/{self.incident.pk}/", {"environment": "local", "service": "*"}, **self.auth)
        self.assertEqual(response.status_code, 200)
        detail = response.data["incident"]
        self.assertFalse(detail["analysis_enabled"])
        self.assertEqual(detail["finding"]["root_service"], "orders-api")
        self.assertTrue(detail["finding"]["next_steps"])

        refused = self.client.post(f"/api/incidents/v1/{self.incident.pk}/analyze/", {"environment": "local", "service": "*"},
                                   format="json", **self.auth)
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(refused.data, {"error": {"code": "analysis_external_disabled"}})
        self.assertFalse(IncidentAnalysis.objects.exists())

        # An analysis queued while the switch was on does not call out once it is off.
        queued = IncidentAnalysis.objects.create(incident=self.incident, requested_by=self.admin, context={"language": "tr"})
        complete_analysis(queued.pk)
        queued.refresh_from_db()
        self.assertEqual((queued.status, queued.failure_code), ("failed", "analysis_external_disabled"))
        urlopen.assert_not_called()

    @patch.dict("os.environ", {"INCIDENT_LLM_ENABLED": "true"})
    def test_switch_on_is_reported(self):
        response = self.client.get(f"/api/incidents/v1/{self.incident.pk}/", {"environment": "local", "service": "*", "language": "en"}, **self.auth)
        self.assertTrue(response.data["incident"]["analysis_enabled"])
        self.assertEqual(response.data["incident"]["finding"]["language"], "en")
