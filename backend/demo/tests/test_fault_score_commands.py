"""Developer command contracts for bounded fault scenarios and score output."""

import io
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase

from demo.faults import validate_experiment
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
