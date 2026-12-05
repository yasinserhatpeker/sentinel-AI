"""The variant experiment must stay behind the chronological data gate."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from demo.management.commands.compare_model_feature_variants import compare_service_variants


class CompareModelFeatureVariantsTests(SimpleTestCase):
    start = datetime(2026, 11, 17, tzinfo=UTC)
    end = datetime(2026, 11, 29, tzinfo=UTC)

    @staticmethod
    def row():
        return SimpleNamespace(
            request_count=10.0, error_rate=0.0, latency_p95_ms=50.0,
            cpu_average=20.0, memory_average_mb=100.0, db_query_p95_ms=10.0, db_query_count=40.0,
            queue_depth_max=0.0, queue_oldest_age_max_seconds=0.0,
            failed_task_count=0.0, feature_values={},
        )

    @patch("demo.management.commands.compare_model_feature_variants.fit_isolation_components")
    @patch("demo.management.commands.compare_model_feature_variants.select_model_features")
    @patch("demo.management.commands.compare_model_feature_variants.split_local_training_rows")
    @patch("demo.management.commands.compare_model_feature_variants.normal_training_features")
    @patch("demo.management.commands.compare_model_feature_variants.collection_report")
    def test_closed_gate_only_previews_fit_features(self, gate, rows, split, select, fit):
        fit_row, calibration_row, holdout_row = self.row(), self.row(), self.row()
        gate.return_value = {
            "ready_for_inactive_candidate": False, "reasons": ["fit_rows_below_100"],
            "fit_rows_by_utc_day": {}, "calibration_rows_by_utc_day": {},
        }
        rows.return_value = [fit_row, calibration_row, holdout_row]
        split.return_value = ([fit_row], [calibration_row], [holdout_row], "utc_day_purged_60m")
        select.return_value = ("request_count", "latency_p95_ms")

        report = compare_service_variants(service="orders-api", start=self.start, end=self.end)

        self.assertFalse(report["ready_for_comparison"])
        self.assertEqual(report["calibration_rows"], 1)
        self.assertEqual(set(report["variants"]), {
            "absolute", "absolute_relative_dependency", "current",
        })
        self.assertTrue(all(item["calibration_alert_count"] is None for item in report["variants"].values()))
        fit.assert_not_called()
        self.assertEqual(select.call_count, 3)
        self.assertTrue(all(call.args[0] == [fit_row] for call in select.call_args_list))

    @patch("demo.management.commands.compare_model_feature_variants.fit_isolation_components")
    @patch("demo.management.commands.compare_model_feature_variants.select_model_features")
    @patch("demo.management.commands.compare_model_feature_variants.split_local_training_rows")
    @patch("demo.management.commands.compare_model_feature_variants.normal_training_features")
    @patch("demo.management.commands.compare_model_feature_variants.collection_report")
    def test_open_gate_fits_only_fit_and_calibration(self, gate, rows, split, select, fit):
        fit_row, calibration_row, holdout_row = self.row(), self.row(), self.row()
        gate.return_value = {
            "ready_for_inactive_candidate": True, "reasons": [],
            "fit_rows_by_utc_day": {}, "calibration_rows_by_utc_day": {},
        }
        rows.return_value = [fit_row, calibration_row, holdout_row]
        split.return_value = ([fit_row], [calibration_row], [holdout_row], "utc_day_purged_60m")
        select.return_value = ("request_count", "latency_p95_ms")
        fit.return_value = (object(), ("request_count", "latency_p95_ms"), 0.5, {}, {
            "calibration_alert_count": 0, "calibration_alert_rate": 0.0,
        })

        report = compare_service_variants(service="orders-api", start=self.start, end=self.end)

        self.assertTrue(report["ready_for_comparison"])
        self.assertEqual(fit.call_count, 3)
        self.assertTrue(all(call.args[0] == [fit_row] for call in fit.call_args_list))
        self.assertTrue(all(call.kwargs["calibration_rows"] == [calibration_row] for call in fit.call_args_list))
        self.assertTrue(all(row is not holdout_row for row in fit.call_args_list[0].args[0]))
