"""Developer command contracts for bounded fault scenarios and score output."""

import io
from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from demo.faults import validate_experiment
from demo.models import DetectorModel
from demo.management.commands.verify_fault_experiments import SCENARIOS


class FaultScoreCommandTests(SimpleTestCase):
    def test_eight_scenarios_cover_eight_distinct_fault_types(self):
        self.assertEqual(len(SCENARIOS), 8)
        self.assertEqual(len({scenario["name"] for scenario in SCENARIOS}), 8)
        self.assertEqual(len({scenario["fault_type"] for scenario in SCENARIOS}), 8)
        for scenario in SCENARIOS:
            validate_experiment(
                scenario["service"], scenario["fault_type"], 60, scenario["parameters"]
            )

    @patch("demo.management.commands.show_model_scores.compare_service_experiments")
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

    @patch("demo.management.commands.show_model_scores.compare_service_experiments")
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
    @patch("demo.management.commands.show_model_scores.compare_service_experiments")
    def test_scores_include_precision_and_false_positive_rate(self, compare):
        compare.return_value = _report("v1", {"active_isolation_forest": _method("v1", 1, 1, 0, 2)})
        output = io.StringIO()
        call_command("show_model_scores", "--service", "payments-api", stdout=output)
        self.assertIn("Precision=1.000 F1=0.667 Recall=0.500 TP=1 FN=1 FP=0 normal=2 FPR=0.000", output.getvalue())

    @patch("demo.management.commands.show_model_scores.compare_service_experiments")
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

    @patch("demo.management.commands.show_model_scores.compare_service_experiments")
    def test_single_service_has_no_pooled_block(self, compare):
        compare.return_value = _report("v1", {"active_isolation_forest": _method("v1", 1, 0, 0, 1)})
        output = io.StringIO()
        call_command("show_model_scores", "--service", "orders-api", stdout=output)
        self.assertNotIn("pooled", output.getvalue())


class ModelScoreFeatureAndCandidateTests(TestCase):
    def model(self, version, status, features):
        now = timezone.now()
        return DetectorModel.objects.create(
            model_version=version, detector_type="isolation_forest", detector_version="1.6.0",
            feature_schema_version="features.v2", environment="local", service="payments-api", status=status,
            configuration={"contamination": 0.05, "n_estimators": 200,
                           "univariate_upper_limits": {"latency_p95_ms": {}, "relative_to_15m.memory_average_mb": {}}},
            feature_names=features, sample_count=713,
            trained_from=now - timedelta(days=4), trained_until=now - timedelta(days=1),
            artifact_path=f"{version}.joblib",
        )

    @patch("demo.management.commands.show_model_scores.compare_service_experiments")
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

    def test_unknown_or_active_candidate_is_rejected(self):
        self.model("if-active", DetectorModel.Status.ACTIVE, ["request_count"])
        for version in ("if-missing", "if-active"):
            with self.subTest(version=version), self.assertRaisesMessage(CommandError, f"candidate_not_found_or_not_trained:{version}"):
                call_command("show_model_scores", "--candidate", version, stdout=io.StringIO())
