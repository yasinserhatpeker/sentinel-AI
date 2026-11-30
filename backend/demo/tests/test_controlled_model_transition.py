"""Controlled report keeps fit, validation and prospective labels separate."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from demo.management.commands.compare_controlled_model_transition import controlled_comparison
from demo.models import DetectionDecision, DetectorModel
from demo.tests.test_detector_comparison import DetectorComparisonTests


class ControlledTransitionTests(TestCase):
    setUp = DetectorComparisonTests.setUp
    _decisions = DetectorComparisonTests._decisions
    def test_closed_gate_reports_baselines_and_blocks_variants(self):
        before = DetectionDecision.objects.count()
        with patch("demo.management.commands.compare_controlled_model_transition.collection_report") as gate, patch(
            "demo.management.commands.compare_controlled_model_transition.fit_isolation_components"
        ) as fit:
            gate.return_value = {"ready_for_inactive_candidate": False, "reasons": ["fit_rows_below_100"]}
            report = controlled_comparison(
                service="orders-api", training_start=self.start - timedelta(days=4),
                training_end=self.start - timedelta(days=1), start=self.start + timedelta(hours=1),
                end=self.start + timedelta(days=1),
            )
        fit.assert_not_called()
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 2)
        self.assertEqual(set(report["methods"]), {"active_isolation_forest", "static_threshold", "median_mad"})
        self.assertEqual(report["methods"]["median_mad"]["missed_experiments"], 1)
        self.assertTrue(all(item["status"] == "blocked" for item in report["variants"].values()))
        self.assertEqual(DetectionDecision.objects.count(), before)
        self.assertEqual(DetectorModel.objects.filter(status=DetectorModel.Status.ACTIVE).count(), 1)

    def test_open_gate_scores_all_variants_on_same_windows(self):
        before = DetectionDecision.objects.count()
        fit_row, calibration_row, validation_row = (SimpleNamespace(window_start=self.start - timedelta(days=n)) for n in (3, 2, 1))
        with patch("demo.management.commands.compare_controlled_model_transition.collection_report") as gate, patch(
            "demo.management.commands.compare_controlled_model_transition.normal_training_features"
        ) as normals, patch(
            "demo.management.commands.compare_controlled_model_transition.split_local_training_rows"
        ) as split, patch(
            "demo.management.commands.compare_controlled_model_transition.fit_isolation_components"
        ) as fit, patch(
            "demo.management.commands.compare_controlled_model_transition.score_isolation_feature"
        ) as score:
            gate.return_value = {"ready_for_inactive_candidate": True, "reasons": []}
            normals.return_value = [fit_row, calibration_row, validation_row]
            split.return_value = ([fit_row], [calibration_row], [validation_row], "utc_day_purged_60m")
            fit.return_value = (object(), ("latency_p95_ms",), 0.5, {}, {
                "calibration_alert_count": 0, "calibration_alert_rate": 0.0,
            })
            score.side_effect = lambda row, **kwargs: (1.0 if getattr(row, "latency_p95_ms", 0) > 500 else -1.0, ())
            report = controlled_comparison(
                service="orders-api", training_start=self.start - timedelta(days=4),
                training_end=self.start - timedelta(hours=12), start=self.start,
                end=self.start + timedelta(days=1),
            )
        self.assertEqual(fit.call_count, 3)
        self.assertTrue(all(call.args[0] == [fit_row] for call in fit.call_args_list))
        self.assertTrue(all(call.kwargs["calibration_rows"] == [calibration_row] for call in fit.call_args_list))
        self.assertEqual(report["methods"]["variant_absolute"]["evaluated_windows"], 3)
        self.assertEqual(report["methods"]["variant_absolute"]["true_positive"], 1)
        self.assertEqual(report["methods"]["variant_absolute"]["false_positive"], 0)
        self.assertEqual(report["methods"]["variant_absolute"]["median_detection_delay_seconds"], 0.0)
        self.assertEqual(report["variants"]["absolute"]["validation_alert_count"], 0)
        self.assertEqual(DetectionDecision.objects.count(), before)
        self.assertEqual(DetectorModel.objects.count(), 1)

    def test_command_rejects_training_overlap(self):
        with self.assertRaisesMessage(CommandError, "controlled_comparison_range_invalid"):
            call_command(
                "compare_controlled_model_transition",
                training_start=(self.start - timedelta(days=1)).isoformat(),
                training_end=(self.start + timedelta(hours=1)).isoformat(),
                start=self.start.isoformat(), end=(self.start + timedelta(days=1)).isoformat(),
                service=["orders-api"],
            )
