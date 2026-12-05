import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from demo.detection.isolation_forest import (
    MODEL_FEATURE_NAMES,
    activate_model,
    calculate_univariate_upper_limits,
    feature_vector,
    score_with_active_model,
    train_isolation_forest,
)
from demo.models import DetectionDecision, DetectorModel, FaultExperiment, GroundTruthWindow, TelemetryFeature
from demo.telemetry_ingestion import FEATURE_V2_NAMES


class IsolationForestLifecycleTests(TestCase):
    start = datetime(2026, 11, 1, tzinfo=UTC)

    def feature(
        self,
        index: int,
        *,
        latency: float,
        error_rate: float = 0.01,
        rolling_latency: float | None = None,
    ) -> TelemetryFeature:
        context = {name: None for name in FEATURE_V2_NAMES}
        context["time.hour_sin"] = 0.0
        context["time.hour_cos"] = 1.0
        context["rolling_15m.latency_p95_ms.mean"] = latency if rolling_latency is None else rolling_latency
        return TelemetryFeature.objects.create(
            schema_version="features.v2",
            window_start=self.start + timedelta(minutes=index * 5),
            environment="local",
            service="orders-api",
            source_window_count=5,
            request_count=100.0 + (index % 5),
            error_rate=error_rate,
            latency_p95_ms=latency,
            cpu_average=20.0 + (index % 4),
            memory_average_mb=128.0,
            db_query_p95_ms=20.0,
            queue_depth_max=1.0,
            queue_oldest_age_max_seconds=0.0,
            queue_enqueue_count=10.0,
            queue_dequeue_count=10.0,
            failed_task_count=0.0,
            feature_values=context,
        )

    def test_training_requires_minimum_time_ordered_samples(self) -> None:
        for index in range(4):
            self.feature(index, latency=100.0 + index)

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            with self.assertRaisesMessage(ValueError, "model_training_insufficient_samples"):
                train_isolation_forest(
                    environment="local",
                    service="orders-api",
                    start=self.start,
                    end=self.start + timedelta(hours=1),
                    minimum_samples=5,
                )

    def test_training_records_frozen_candidate_feature_set(self) -> None:
        for index in range(60):
            self.feature(index, latency=100.0 + (index % 7))
        candidates = ("request_count", "latency_p95_ms", "cpu_average")
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="orders-api", start=self.start,
                end=self.start + timedelta(hours=5), candidate_names=candidates,
            )
        self.assertEqual(model.status, DetectorModel.Status.TRAINED)
        self.assertEqual(model.configuration["candidate_feature_names"], list(candidates))
        self.assertTrue(set(model.feature_names).issubset(candidates))

    def test_training_activation_artifact_and_scoring_are_traceable(self) -> None:
        for index in range(60):
            self.feature(index, latency=100.0 + (index % 7))

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local",
                service="orders-api",
                start=self.start,
                end=self.start + timedelta(hours=5),
                minimum_samples=50,
                contamination=0.05,
                random_state=7,
            )

            self.assertEqual(model.status, DetectorModel.Status.TRAINED)
            self.assertEqual(model.sample_count, 60)
            self.assertTrue(set(model.feature_names).issubset(MODEL_FEATURE_NAMES))
            self.assertLessEqual(len(model.feature_names), 12)
            self.assertTrue((Path(directory) / model.artifact_path).is_file())
            diagnostics = model.configuration["training_diagnostics"]
            self.assertEqual(diagnostics["fit_sample_count"], 48)
            self.assertEqual(diagnostics["calibration_sample_count"], 12)
            self.assertLessEqual(diagnostics["calibration_alert_rate"], 0.1)
            self.assertLessEqual(diagnostics["score_min"], diagnostics["score_p50"])
            self.assertLessEqual(diagnostics["score_p50"], diagnostics["score_p95"])
            self.assertLessEqual(diagnostics["score_p95"], diagnostics["score_max"])

            active = activate_model(model)
            self.assertEqual(active.status, DetectorModel.Status.ACTIVE)
            self.assertIsNotNone(active.activated_at)

            outlier = self.feature(60, latency=5000.0, error_rate=0.8)
            first = score_with_active_model(outlier)
            second = score_with_active_model(outlier)

            self.assertIsNotNone(first)
            self.assertEqual(first.pk, second.pk)
            self.assertTrue(first.is_anomaly)
            self.assertEqual(first.detector_type, "isolation_forest")
            self.assertEqual(first.model_version, model.model_version)
            self.assertEqual(first.feature_id, outlier.pk)
            self.assertEqual(DetectionDecision.objects.filter(model_version=model.model_version).count(), 1)

    def test_relative_features_expose_realistic_single_metric_latency_spike(self) -> None:
        for index in range(60):
            self.feature(index, latency=100.0 + (index % 7), error_rate=0.01)

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local",
                service="orders-api",
                start=self.start,
                end=self.start + timedelta(hours=5),
                minimum_samples=50,
                contamination=0.05,
                random_state=42,
            )
            activate_model(model)
            latency_spike = self.feature(60, latency=800.0, error_rate=0.01, rolling_latency=100.0)
            vector = feature_vector(latency_spike)
            decision = score_with_active_model(latency_spike)

        relative_latency_index = MODEL_FEATURE_NAMES.index("relative_to_15m.latency_p95_ms")
        self.assertAlmostEqual(vector[relative_latency_index], 7.0, places=6)
        self.assertLess(len(model.feature_names), model.sample_count)
        self.assertIsNotNone(decision)
        self.assertTrue(decision.is_anomaly)
        self.assertIn("isolation_forest.univariate_guard.latency_p95_ms", decision.reasons)

    def test_univariate_guard_catches_repeated_latency_after_rolling_baseline_rises(self) -> None:
        for index in range(60):
            self.feature(index, latency=80.0 + (index % 7), error_rate=0.0)

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="orders-api", start=self.start,
                end=self.start + timedelta(hours=5), minimum_samples=50,
                contamination=0.05, random_state=42,
            )
            activate_model(model)
            repeated_spike = self.feature(60, latency=779.0, error_rate=0.0, rolling_latency=553.0)
            decision = score_with_active_model(repeated_spike)

        self.assertIsNotNone(decision)
        self.assertTrue(decision.is_anomaly)
        self.assertGreaterEqual(decision.score, decision.threshold)
        self.assertIn("isolation_forest.univariate_guard.latency_p95_ms", decision.reasons)

    def test_univariate_guard_catches_failed_tasks_after_clean_zero_history(self) -> None:
        for index in range(60):
            self.feature(index, latency=80.0 + (index % 7), error_rate=0.0)

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="orders-api", start=self.start,
                end=self.start + timedelta(hours=5), minimum_samples=50,
                contamination=0.05, random_state=42,
            )
            activate_model(model)
            failing = self.feature(60, latency=82.0, error_rate=0.0)
            failing.failed_task_count = 189.0
            failing.save(update_fields=["failed_task_count"])
            decision = score_with_active_model(failing)

        self.assertIsNotNone(decision)
        self.assertTrue(decision.is_anomaly)
        self.assertIn("isolation_forest.univariate_guard.failed_task_count", decision.reasons)

    def test_training_uses_ground_truth_instead_of_baseline_predictions(self) -> None:
        features = [self.feature(index, latency=100.0 + (index % 7)) for index in range(51)]
        DetectionDecision.objects.create(
            feature=features[0], environment="local", service="orders-api",
            detector_type="median_mad", detector_version="1.1.0",
            configuration_version="median-mad.default.v2", score=100.0,
            normalized_score=1.0, threshold=3.5, is_anomaly=True,
            severity=DetectionDecision.Severity.CRITICAL, reasons=["median_mad.false_positive"],
        )
        user = get_user_model().objects.create_superuser(username="operator", password="test-password")
        experiment = FaultExperiment.objects.create(
            environment="local", service="orders-api",
            fault_type=FaultExperiment.FaultType.HIGH_LATENCY,
            status=FaultExperiment.Status.COMPLETED, parameters={"delay_ms": 500},
            duration_seconds=60, seed=42, created_by=user,
        )
        GroundTruthWindow.objects.create(
            experiment=experiment, environment="local", service="orders-api",
            window_start=features[-1].window_start,
            label=GroundTruthWindow.Label.FAULT_ACTIVE, fault_severity=1.0,
        )

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="orders-api", start=self.start,
                end=self.start + timedelta(hours=5), minimum_samples=50,
            )

        self.assertEqual(model.sample_count, 50)

    def test_non_local_training_is_rejected_before_artifact_creation(self) -> None:
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            with self.assertRaisesMessage(ValueError, "model_training_environment_must_be_local"):
                train_isolation_forest(
                    environment="production",
                    service="orders-api",
                    start=self.start,
                    end=self.start + timedelta(hours=1),
                )
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_training_rejects_constant_feature_history(self) -> None:
        for index in range(50):
            row = self.feature(index, latency=100.0)
            row.request_count = 100.0
            row.cpu_average = 20.0
            row.save(update_fields=["request_count", "cpu_average"])
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            with self.assertRaisesMessage(ValueError, "model_training_insufficient_feature_coverage"):
                train_isolation_forest(
                    environment="local", service="orders-api", start=self.start,
                    end=self.start + timedelta(hours=5), minimum_samples=50,
                )
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_sparse_unlabelled_error_spikes_do_not_raise_normal_guard(self) -> None:
        rows = [self.feature(index, latency=100.0 + index % 3,
                             error_rate=1.0 if index < 5 else 0.0)
                for index in range(100)]
        limits = calculate_univariate_upper_limits(rows)
        self.assertAlmostEqual(limits["error_rate"]["upper_limit"], 0.05)

    def test_disjoint_day_training_calibration_and_validation(self) -> None:
        for day in range(4):
            for offset in range(50):
                index = day * 288 + (238 if day == 1 else 0) + offset
                self.feature(index, latency=100.0 + (offset % 7))

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="orders-api", start=self.start,
                end=self.start + timedelta(days=5), minimum_samples=50,
            )

        diagnostics = model.configuration["training_diagnostics"]
        self.assertEqual(diagnostics["split_strategy"], "utc_day_purged_60m")
        self.assertEqual(diagnostics["fit_sample_count"], 88)
        self.assertEqual(diagnostics["calibration_sample_count"], 50)
        self.assertEqual(diagnostics["validation_sample_count"], 50)
        self.assertEqual(diagnostics["fit_day_count"], 2)
        self.assertEqual(diagnostics["calibration_day_count"], 1)
        self.assertEqual(diagnostics["validation_day_count"], 1)
        self.assertEqual(diagnostics["embargo_window_count"], 12)
        self.assertLess(model.trained_until, self.start + timedelta(days=3))

    def test_same_day_history_reports_weaker_window_fallback(self) -> None:
        for index in range(110):
            self.feature(index, latency=100.0 + index % 7)

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="orders-api", start=self.start,
                end=self.start + timedelta(days=1), minimum_samples=50,
            )

        self.assertEqual(model.configuration["training_diagnostics"]["split_strategy"], "window_fallback")
        self.assertGreater(model.configuration["training_diagnostics"]["validation_sample_count"], 0)

    def test_unhealthy_and_sparse_windows_are_excluded_and_latest_normals_validate(self) -> None:
        rows = [self.feature(index, latency=100.0 + (index % 7)) for index in range(125)]
        rows[2].error_rate = 1.5
        rows[2].save(update_fields=["error_rate"])
        rows[3].error_rate = 0.5
        rows[3].save(update_fields=["error_rate"])
        rows[4].source_window_count = 1
        rows[4].save(update_fields=["source_window_count"])

        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            model = train_isolation_forest(
                environment="local", service="orders-api", start=self.start,
                end=self.start + timedelta(hours=11), minimum_samples=50,
            )

        diagnostics = model.configuration["training_diagnostics"]
        self.assertEqual(diagnostics["excluded_window_count"], 3)
        self.assertEqual(diagnostics["validation_sample_count"], 25)
        self.assertEqual(model.sample_count, 97)
        self.assertEqual(model.trained_until, rows[99].window_start)
        self.assertIsNotNone(diagnostics["validation_alert_rate"])
        self.assertLessEqual(diagnostics["validation_alert_rate"], 0.1)
