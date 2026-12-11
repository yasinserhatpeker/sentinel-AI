from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from sentinel.tasks import materialize_completed_telemetry_features


class CompletedFeatureTaskTests(TestCase):
    @patch("sentinel.incidents.correlation.resolve_quiet_incidents")
    @patch("sentinel.incidents.correlation.correlate_window")
    @patch("sentinel.detection.evaluation.evaluate_experiments_for_window")
    @patch("sentinel.detection.service.score_feature_window")
    @patch("sentinel.tasks.materialize_feature_window", return_value=5)
    @patch("sentinel.tasks.completed_minute_start")
    def test_default_run_materializes_the_last_fully_completed_five_minute_window(
        self, completed_minute, materialize, score, evaluate, correlate, resolve
    ) -> None:
        completed_minute.return_value = datetime(2026, 11, 18, 13, 7, tzinfo=timezone.utc)

        result = materialize_completed_telemetry_features.run()

        expected_window = datetime(2026, 11, 18, 13, 0, tzinfo=timezone.utc)
        self.assertEqual(result, 5)
        materialize.assert_called_once_with(expected_window)
        score.assert_called_once_with(expected_window)
        evaluate.assert_called_once_with(expected_window)
        correlate.assert_called_once_with(expected_window)
        resolve.assert_called_once_with()

