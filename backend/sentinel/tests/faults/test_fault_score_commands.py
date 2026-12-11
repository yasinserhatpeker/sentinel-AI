"""Developer command contracts for bounded fault scenarios and score output."""

import io
import json
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from sentinel.tests.helpers import seed_demo_fault_targets
from sentinel.faults.orchestration import validate_experiment
from sentinel.models import DetectorModel
from sentinel.management.commands.verify_fault_experiments import SCENARIOS


class FaultScoreCommandTests(SimpleTestCase):
    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_terminal_scores_show_measured_counts(self, compare):
        compare.return_value = {
            "experiment_support": {
                "completed_in_range": 2,
                "eligible_experiments": 2,
                "experiments_with_common_fault_windows": 2,
                "common_decision_windows": 8,
            },
            "methods": {
                "active_isolation_forest": {
                    "identity": {"model_version": "trained-v1"},
                    "fault_windows": 4, "normal_windows": 4,
                    "f1_score": 0.75, "recall": 0.75,
                    "true_positive": 3, "false_negative": 1, "false_positive": 1,
                }
            },
        }
        output = io.StringIO()
        call_command("show_model_scores", "--service", "orders-api", stdout=output)
        self.assertIn("F1=0.750 Recall=0.750 TP=3 FN=1 FP=1 normal=4", output.getvalue())

    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_terminal_does_not_invent_scores_without_fault_windows(self, compare):
        compare.return_value = {
            "experiment_support": {
                "completed_in_range": 0,
                "eligible_experiments": 0,
                "experiments_with_common_fault_windows": 0,
                "common_decision_windows": 0,
            },
            "methods": {
                "active_isolation_forest": {
                    "identity": {"model_version": "trained-v1"},
                    "fault_windows": 0, "normal_windows": 0,
                }
            },
        }
        output = io.StringIO()
        call_command("show_model_scores", "--service", "orders-api", stdout=output)
        self.assertIn("F1=— Recall=— | no eligible fault windows", output.getvalue())


def _method(version, tp, fn, fp, normal):
    return {
        "identity": {"model_version": version},
        "fault_windows": tp + fn, "normal_windows": normal,
        "true_positive": tp, "false_negative": fn, "false_positive": fp,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn), "f1_score": 2 * tp / (2 * tp + fp + fn),
        "false_positive_rate": fp / normal if normal else None,
    }


def _report(active_version, methods):
    return {
        "active_model_version": active_version,
        "experiment_support": {
            "completed_in_range": 1, "eligible_experiments": 1,
            "experiments_with_common_fault_windows": 1, "common_decision_windows": 4,
        },
        "methods": methods,
    }


class ModelScoreReportTests(SimpleTestCase):
    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_scores_include_precision_and_false_positive_rate(self, compare):
        compare.return_value = _report("v1", {"active_isolation_forest": _method("v1", 1, 1, 0, 2)})
        output = io.StringIO()
        call_command("show_model_scores", "--service", "payments-api", stdout=output)
        self.assertIn("Precision=1.000 F1=0.667 Recall=0.500 TP=1 FN=1 FP=0 normal=2 FPR=0.000", output.getvalue())

    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_pooled_totals_add_windows_across_services(self, compare):
        compare.side_effect = [
            _report("v1", {"active_isolation_forest": _method("v1", 1, 1, 0, 2), "median_mad": _method(None, 2, 0, 2, 2)}),
            _report("v2", {"active_isolation_forest": _method("v2", 2, 0, 0, 0), "median_mad": _method(None, 2, 0, 0, 0)}),
        ]
        output = io.StringIO()
        call_command("show_model_scores", "--service", "payments-api", "--service", "orders-api", stdout=output)
        text = output.getvalue()
        self.assertIn("All selected services, pooled windows", text)
        self.assertIn("active_isolation_forest: Precision=1.000 F1=0.857 Recall=0.750 TP=3 FN=1 FP=0 normal=2 FPR=0.000", text)
        self.assertIn("median_mad: Precision=0.667 F1=0.800 Recall=1.000 TP=4 FN=0 FP=2 normal=2 FPR=1.000", text)

    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_single_service_has_no_pooled_block(self, compare):
        compare.return_value = _report("v1", {"active_isolation_forest": _method("v1", 1, 0, 0, 1)})
        output = io.StringIO()
        call_command("show_model_scores", "--service", "orders-api", stdout=output)
        self.assertNotIn("pooled", output.getvalue())


class ModelScoreSummaryTests(TestCase):
    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_summary_has_one_row_per_service_and_pooled_methods(self, compare):
        compare.side_effect = [
            _report("v1", {"active_isolation_forest": _method("v1", 1, 1, 0, 2), "static_threshold": _method(None, 0, 2, 0, 2)}),
            _report("v2", {"active_isolation_forest": _method("v2", 2, 0, 0, 0), "static_threshold": _method(None, 2, 0, 0, 0)}),
        ]
        output = io.StringIO()
        call_command("show_model_scores", "--summary", "--lang", "en", "--service", "payments-api", "--service", "orders-api", stdout=output)
        text = output.getvalue()
        self.assertRegex(text, r"payments-api\s+2\s+0\.667 \(1/2\)\s+0\.000 \(0/2\)")
        self.assertRegex(text, r"Isolation Forest\s+1\.000\s+0\.750\s+0\.857\s+3\s+1\s+0/2")
        self.assertRegex(text, r"Static threshold\s+1\.000\s+0\.500\s+0\.667\s+2\s+2\s+0/2")
        self.assertNotIn("IF candidate", text)
        self.assertIn("Services    : 2 services", text)
        self.assertIn("Experiments : 2 fault experiments", text)
        self.assertIn("Windows     : 6 five-minute test windows (4 fault, 2 normal)", text)

    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_summary_explains_an_empty_range(self, compare):
        compare.return_value = _report("v1", {"active_isolation_forest": {
            "identity": {"model_version": "v1"}, "fault_windows": 0, "normal_windows": 0,
            "true_positive": 0, "false_negative": 0, "false_positive": 0,
        }})
        output = io.StringIO()
        call_command("show_model_scores", "--summary", "--lang", "en", "--service", "orders-api", stdout=output)
        self.assertIn("No fault windows to score.", output.getvalue())


class ModelScoreFeatureAndCandidateTests(TestCase):
    def model(self, version, status, features):
        now = timezone.now()
        return DetectorModel.objects.create(
            model_version=version, detector_type="isolation_forest", detector_version="1.6.0",
            feature_schema_version="features.v2", environment="local", service="payments-api", status=status,
            configuration={"contamination": 0.05, "n_estimators": 200,
                           "univariate_upper_limits": {"latency_p95_ms": {}, "relative_to_15m.memory_average_mb": {}},
                           "training_diagnostics": {"split_strategy": "utc_day_purged_60m", "fit_sample_count": 466, "fit_day_count": 2,
                                                    "calibration_alert_count": 3, "calibration_sample_count": 247, "calibration_alert_rate": 3 / 247,
                                                    "validation_alert_count": 0, "validation_sample_count": 186, "validation_alert_rate": 0.0}},
            feature_names=features, sample_count=713,
            trained_from=now - timedelta(days=4), trained_until=now - timedelta(days=1),
            artifact_path=f"{version}.joblib",
        )

    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_features_and_candidate_are_listed_and_scored(self, compare):
        self.model("if-active", DetectorModel.Status.ACTIVE, ["request_count", "memory_average_mb"])
        candidate = self.model("if-candidate", DetectorModel.Status.TRAINED, ["request_count", "latency_p95_ms"])
        compare.return_value = _report("if-active", {
            "active_isolation_forest": _method("if-active", 1, 1, 0, 2),
            "candidate_isolation_forest": _method("if-candidate", 2, 0, 0, 2),
        })
        output = io.StringIO()
        call_command("show_model_scores", "--candidate", "if-candidate", "--features", stdout=output)
        text = output.getvalue()
        self.assertEqual(compare.call_args.kwargs["service"], "payments-api")
        self.assertEqual(compare.call_args.kwargs["candidate"], candidate)
        self.assertIn("active model if-active | detector 1.6.0 | features.v2", text)
        self.assertIn("features (2): request_count, memory_average_mb", text)
        self.assertIn("features (2): request_count, latency_p95_ms", text)
        self.assertIn("guards (2): latency_p95_ms, relative_to_15m.memory_average_mb", text)
        self.assertIn("candidate_isolation_forest (if-candidate): Precision=1.000 F1=1.000 Recall=1.000", text)
        self.assertIn(
            "training data (utc_day_purged_60m): fit 466 windows / 2 days | calibration 3/247 alerts (1.2%) | "
            "validation 0/186 alerts (0.0%)", text,
        )

    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_training_table_lists_alert_rates_and_inputs_without_scoring(self, compare):
        self.model("if-active", DetectorModel.Status.ACTIVE, ["request_count", "relative_to_15m.latency_p95_ms"])
        output = io.StringIO()
        call_command("show_model_scores", "--training", "--lang", "en", "--service", "payments-api", "--service", "orders-api", stdout=output)
        text = output.getvalue()
        compare.assert_not_called()
        self.assertRegex(text, r"payments-api\s+if-active\s+1\.6\.0\s+466\s+2\s+3/247 \(1\.2%\)\s+0/186 \(0\.0%\)")
        self.assertIn("orders-api         no active model", text)
        self.assertRegex(text, r"All services\s+3/247 \(1\.2%\)\s+0/186 \(0\.0%\)")
        self.assertRegex(text, r"payments-api \(2\)\s+requests, latency vs 15-min mean")
        self.assertRegex(text, r"Single-metric guards\n  latency p95, memory vs 15-min mean")

    @patch("sentinel.management.commands.show_model_scores.compare_service_experiments")
    def test_training_and_summary_default_to_turkish(self, compare):
        self.model("if-active", DetectorModel.Status.ACTIVE, ["request_count", "relative_to_15m.latency_p95_ms"])
        compare.return_value = _report("if-active", {"active_isolation_forest": _method("if-active", 1, 1, 0, 2)})
        output = io.StringIO()
        call_command("show_model_scores", "--training", "--service", "payments-api", stdout=output)
        call_command("show_model_scores", "--summary", "--service", "payments-api", stdout=output)
        text = output.getvalue()
        self.assertRegex(text, r"payments-api\s+if-active\s+1\.6\.0\s+466\s+2\s+3/247 \(%1,2\)\s+0/186 \(%0,0\)")
        self.assertRegex(text, r"payments-api \(2\)\s+istek sayısı, gecikme / 15 dk ort\.")
        self.assertRegex(text, r"Tek metrikli sınırlar\n  gecikme p95, bellek / 15 dk ort\.")
        self.assertRegex(text, r"payments-api\s+2\s+0,667 \(1/2\)")
        self.assertIn("Pencere : 4 beş dakikalık test penceresi (2 arıza, 2 normal)", text)
        self.assertIn("Eğitim  : 466 normal pencere, pencere başına 2 metrik", text)
        self.assertRegex(text, r"Isolation Forest\s+1,000\s+0,500\s+0,667\s+1\s+1\s+0/2")

    def test_unknown_or_active_candidate_is_rejected(self):
        self.model("if-active", DetectorModel.Status.ACTIVE, ["request_count"])
        for version in ("if-missing", "if-active"):
            with self.subTest(version=version), self.assertRaisesMessage(CommandError, f"candidate_not_found_or_not_trained:{version}"):
                call_command("show_model_scores", "--candidate", version, stdout=io.StringIO())


def _external(subset_key, subset, tp, fp, fn, tn, detected, cases, baseline):
    return {
        subset_key: subset, "true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
        "case_level": {"detected_cases": detected, "test_cases": cases},
        "mapped_fields": ["request_count", "latency_p95_ms", "cpu_average", "memory_average_mb"][: 4 if subset_key == "subset" else 3],
        "test_fault_windows": tp + fn, "test_normal_windows": fp + tn,
        "baseline_robust_z": dict(zip(("true_positive", "false_positive", "false_negative"), baseline)),
    }


class ExternalScoreCommandTests(SimpleTestCase):
    def write(self, folder, name, payload):
        (Path(folder) / name).write_text(json.dumps(payload))

    def test_subsets_and_pooled_totals_per_dataset(self):
        with tempfile.TemporaryDirectory() as folder:
            self.write(folder, "A-RE1-SS-carts.json", _external("subset", "RE1-SS", 24, 0, 1, 25, 24, 25, (24, 0, 1)))
            self.write(folder, "A-RE1-SS-user.json", _external("subset", "RE1-SS", 20, 4, 5, 21, 22, 25, (25, 0, 0)))
            self.write(folder, "A-RE2-TT-ts-auth-service.json", _external("subset", "RE2-TT", 10, 0, 0, 10, 10, 10, (9, 1, 1)))
            self.write(folder, "A-petshop-low_traffic-node.json", _external("scenario", "low_traffic", 3, 1, 2, 0, 4, 4, (2, 1, 3)))
            self.write(folder, "B-RE1-SS-carts.json", _external("subset", "RE1-SS", 1, 1, 1, 1, 1, 1, (1, 1, 1)))
            output = io.StringIO()
            call_command("show_external_scores", folder, "--lang", "en", stdout=output)
        text = output.getvalue()
        self.assertIn("EXTERNAL VALIDATION  ·  variant A (contamination 0.05, default)  ·  4 result files", text)
        self.assertIn("RCAEval (Sock Shop, Train Ticket)\n  Source  : https://zenodo.org/records/14590730", text)
        self.assertIn("Models  : 3 service models (one per service and subset)", text)
        self.assertIn("Cases   : 60 fault cases", text)
        self.assertIn("Windows : 120 five-minute test windows (60 fault, 60 normal)", text)
        self.assertIn("Metrics : 4 metrics: CPU, latency p95, memory, requests", text)
        self.assertRegex(text, r"RE1-SS\s+2\s+50\s+100\s+0\.917\s+0\.880\s+0\.898\s+46/50\s+0\.990")
        self.assertRegex(text, r"pooled\s+3\s+60\s+120\s+0\.931\s+0\.900\s+0\.915\s+56/60\s+0\.975")
        self.assertIn("Amazon PetShop\n  Source  : https://github.com/amazon-science/petshop-root-cause-analysis", text)
        self.assertRegex(text, r"low_traffic\s+1\s+4\s+6\s+0\.750\s+0\.600\s+0\.667\s+4/4\s+0\.500")

    def test_stored_final_run_reproduces_the_documented_totals(self):
        output = io.StringIO()
        call_command("show_external_scores", "--lang", "en", stdout=output)
        text = output.getvalue()
        self.assertIn("variant A (contamination 0.05, default)  ·  40 result files", text)
        self.assertIn("Cases   : 430 fault cases", text)
        self.assertIn("Windows : 1,419 five-minute test windows", text)
        self.assertRegex(text, r"pooled\s+20\s+430\s+1,419\s+0\.878\s+0\.887\s+0\.883\s+388/430\s+0\.921")
        self.assertRegex(text, r"pooled\s+20\s+68\s+340\s+0\.961\s+0\.640\s+0\.768\s+60/68\s+0\.665")

    def test_turkish_is_the_default_with_turkish_numbers(self):
        output = io.StringIO()
        call_command("show_external_scores", stdout=output)
        text = output.getvalue()
        self.assertIn("DIŞ DOĞRULAMA  ·  varyant A (contamination 0,05, varsayılan)  ·  40 sonuç dosyası", text)
        self.assertIn("Model   : 20 servis modeli (her servis ve alt küme için bir model)", text)
        self.assertIn("Pencere : 1.419 beş dakikalık test penceresi (709 arıza, 710 normal)", text)
        self.assertIn("Metrik  : 4 metrik: bellek, gecikme p95, istek sayısı, işlemci", text)
        self.assertRegex(text, r"toplam\s+20\s+430\s+1\.419\s+0,878\s+0,887\s+0,883\s+388/430\s+0,921")

    def test_missing_folder_or_variant_fails(self):
        with self.assertRaisesMessage(CommandError, "results_folder_not_found"):
            call_command("show_external_scores", "/does/not/exist", stdout=io.StringIO())
        with tempfile.TemporaryDirectory() as folder:
            self.write(folder, "A-RE1-SS-carts.json", _external("subset", "RE1-SS", 1, 0, 0, 1, 1, 1, (1, 0, 0)))
            with self.assertRaisesMessage(CommandError, "no_results_for_variant:B"):
                call_command("show_external_scores", folder, "--variant", "B", stdout=io.StringIO())


class FaultScenarioTargetTests(TestCase):
    """The verification scenarios fit the demo system's declared targets."""

    def setUp(self):
        seed_demo_fault_targets()

    def test_eight_scenarios_cover_eight_distinct_fault_types(self):
        self.assertEqual(len(SCENARIOS), 8)
        self.assertEqual(len({scenario["name"] for scenario in SCENARIOS}), 8)
        self.assertEqual(len({scenario["fault_type"] for scenario in SCENARIOS}), 8)
        for scenario in SCENARIOS:
            validate_experiment(
                scenario["service"], scenario["fault_type"], 60, scenario["parameters"]
            )
