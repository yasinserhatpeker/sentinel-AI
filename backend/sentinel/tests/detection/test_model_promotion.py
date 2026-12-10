from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from sentinel.detection.promotion import MINIMUM_SUPPORT, promotion_review
from sentinel.models import DetectorModel


class ModelPromotionReviewTests(TestCase):
    def candidate(self, diagnostics=None):
        now = timezone.now()
        return DetectorModel.objects.create(
            model_version="if-review-candidate", detector_type="isolation_forest",
            detector_version="1.5.0", feature_schema_version="features.v2",
            environment="local", service="orders-api", status=DetectorModel.Status.TRAINED,
            configuration={"training_diagnostics": diagnostics or {}},
            feature_names=["request_count", "latency_p95_ms"], sample_count=120,
            trained_from=now - timedelta(days=5), trained_until=now - timedelta(days=2),
            artifact_path="if-review-candidate.joblib",
        )

    @patch("sentinel.detection.promotion.compare_service_experiments")
    def test_missing_independent_support_blocks_without_scoring(self, compare):
        result = promotion_review(self.candidate())
        self.assertFalse(result["eligible"])
        self.assertIn("independent_day_split_unavailable", result["reasons"])
        compare.assert_not_called()

    @patch("sentinel.detection.promotion.compare_service_experiments")
    def test_fresh_same_window_improvement_can_be_reviewed(self, compare):
        diagnostics = {**MINIMUM_SUPPORT, "split_strategy": "utc_day_purged_60m"}
        compare.return_value = {
            "clean_controls": {"common_windows": 8, "active_alerts": 1, "candidate_alerts": 1},
            "experiment_support": {"experiments_with_common_fault_windows": 4},
            "experiments": [
                {"fault_type": kind, "common_fault_windows": 1}
                for kind in ("latency", "errors", "queue", "latency")
            ],
            "methods": {
                "candidate_isolation_forest": {
                    "normal_windows": 8, "missed_experiments": 0, "false_positive": 0,
                },
                "active_isolation_forest": {
                    "normal_windows": 8, "missed_experiments": 1, "false_positive": 0,
                },
            },
        }
        result = promotion_review(self.candidate(diagnostics))
        self.assertTrue(result["eligible"])
        self.assertFalse(result["already_active"])
        compare.assert_called_once()
        self.assertTrue(compare.call_args.kwargs["bound_labels"])

    @patch("sentinel.detection.promotion.compare_service_experiments")
    def test_equal_fault_outcomes_do_not_promote_without_improvement(self, compare):
        diagnostics = {**MINIMUM_SUPPORT, "split_strategy": "utc_day_purged_60m"}
        compare.return_value = {
            "clean_controls": {"common_windows": 8, "active_alerts": 1, "candidate_alerts": 1},
            "experiment_support": {"experiments_with_common_fault_windows": 4},
            "experiments": [
                {"fault_type": kind, "common_fault_windows": 1}
                for kind in ("latency", "errors", "queue", "latency")
            ],
            "methods": {
                "candidate_isolation_forest": {
                    "normal_windows": 8, "missed_experiments": 1, "false_positive": 0,
                },
                "active_isolation_forest": {
                    "normal_windows": 8, "missed_experiments": 1, "false_positive": 0,
                },
            },
        }
        result = promotion_review(self.candidate(diagnostics))
        self.assertFalse(result["eligible"])
        self.assertIn("no_independent_improvement", result["reasons"])
