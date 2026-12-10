"""Same-window, read-only detector comparison evidence."""

import io
import json
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import joblib
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.test.utils import override_settings
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from sentinel.detection.baseline import MedianMadDetector, StaticThresholdDetector
from sentinel.detection.comparison import _measured_fault_effect, compare_service_experiments
from sentinel.models import DetectionDecision, DetectorEvaluation, DetectorModel, FaultExperiment, GroundTruthWindow, TelemetryFeature


class DetectorComparisonTests(TestCase):
    def setUp(self):
        self.start = datetime(2026, 11, 27, 0, 0, tzinfo=UTC)
        user = get_user_model().objects.create_superuser(username="comparison-operator", password="test-password")
        self.experiment = FaultExperiment.objects.create(
            environment="local", service="orders-api", fault_type=FaultExperiment.FaultType.HIGH_LATENCY,
            status=FaultExperiment.Status.COMPLETED, parameters={"delay_ms": 300}, duration_seconds=300,
            seed=99, created_by=user, started_at=self.start + timedelta(hours=2),
        )
        self.features = []
        TelemetryFeature.objects.create(
            schema_version="features.v2", environment="local", service="orders-api",
            window_start=self.start + timedelta(hours=1, minutes=55),
            source_window_count=5, request_count=20, error_rate=0,
            latency_p95_ms=100, feature_values={},
        )
        for hour, label in ((0, GroundTruthWindow.Label.NORMAL), (2, GroundTruthWindow.Label.FAULT_ACTIVE), (4, GroundTruthWindow.Label.NORMAL)):
            at = self.start + timedelta(hours=hour)
            self.features.append(TelemetryFeature.objects.create(
                schema_version="features.v2", environment="local", service="orders-api",
                window_start=at, source_window_count=5, request_count=20, error_rate=0,
                latency_p95_ms=100 if hour != 2 else 800, feature_values={},
            ))
            GroundTruthWindow.objects.create(
                experiment=self.experiment, environment="local", service="orders-api",
                window_start=at, label=label, fault_severity=1.0 if hour == 2 else 0.0,
            )
        self.active = DetectorModel.objects.create(
            environment="local", service="orders-api", status=DetectorModel.Status.ACTIVE,
            detector_type="isolation_forest", detector_version="1.5.0", model_version="current-model",
            feature_schema_version="features.v2", configuration={}, feature_names=["latency_p95_ms"],
            sample_count=100, trained_from=self.start - timedelta(days=3),
            trained_until=self.start - timedelta(days=2), artifact_path="unused.joblib",
        )
        DetectorModel.objects.filter(pk=self.active.pk).update(created_at=self.start - timedelta(days=1))
        self.active.refresh_from_db()
        self.identities = {
            "static": StaticThresholdDetector().metadata(),
            "mad": MedianMadDetector().metadata(),
        }
        self._decisions(self.identities["static"], (False, True, False))
        self._decisions(self.identities["mad"], (False, False, False))
        self._decisions(
            ("isolation_forest", "1.5.0", "isolation-forest.current-model", "current-model"),
            (False, True, True),
        )

    def _decisions(self, identity, predictions):
        if not isinstance(identity, tuple):
            identity = (identity.detector_type, identity.detector_version, identity.configuration_version, identity.model_version)
        for feature, predicted in zip(self.features, predictions):
            DetectionDecision.objects.create(
                feature=feature, environment="local", service="orders-api",
                detector_type=identity[0], detector_version=identity[1],
                configuration_version=identity[2], model_version=identity[3],
                is_anomaly=predicted, severity="warning" if predicted else "normal",
            )

    def report(self):
        return compare_service_experiments(
            service="orders-api", start=self.start, end=self.start + timedelta(days=1),
        )

    def test_same_windows_include_counts_support_and_delay_without_writes(self):
        before = DetectionDecision.objects.count()
        output = io.StringIO()
        call_command(
            "compare_fault_detectors", start=self.start.isoformat(),
            end=(self.start + timedelta(days=1)).isoformat(), service=["orders-api"], stdout=output,
        )
        report = json.loads(output.getvalue())[0]
        support = report["experiment_support"]
        self.assertEqual(support["common_decision_windows"], 3)
        self.assertEqual(support["experiments_with_common_fault_windows"], 1)
        active = report["methods"]["active_isolation_forest"]
        self.assertEqual((active["true_positive"], active["false_positive"], active["false_negative"]), (1, 1, 0))
        self.assertEqual(active["evaluated_windows"], 3)
        self.assertEqual(active["median_detection_delay_seconds"], 0.0)
        self.assertEqual(report["methods"]["static_threshold"]["false_positive"], 0)
        self.assertEqual(report["methods"]["median_mad"]["false_negative"], 1)
        self.assertIsNone(report["candidate_model_version"])
        self.assertEqual(DetectionDecision.objects.count(), before)
        self.assertEqual(DetectorEvaluation.objects.count(), 0)

    def test_missing_decision_removes_window_for_every_method(self):
        DetectionDecision.objects.filter(
            detector_type="median_mad", feature=self.features[2],
        ).delete()
        report = self.report()
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 2)
        self.assertEqual(report["experiment_support"]["missing_decisions_by_method"]["median_mad"], 1)
        self.assertEqual(report["methods"]["active_isolation_forest"]["false_positive"], 0)

    def test_candidate_created_after_fault_cannot_reuse_it_as_holdout(self):
        candidate = DetectorModel.objects.create(
            environment="local", service="orders-api", status=DetectorModel.Status.TRAINED,
            detector_type="isolation_forest", detector_version="1.5.0", model_version="later-candidate",
            feature_schema_version="features.v2", configuration={}, feature_names=["latency_p95_ms"],
            sample_count=100, trained_from=self.start - timedelta(days=3),
            trained_until=self.start - timedelta(days=2), artifact_path="unused-candidate.joblib",
        )
        report = compare_service_experiments(
            service="orders-api", start=self.start, end=self.start + timedelta(days=1), candidate=candidate,
        )
        self.assertEqual(report["experiment_support"]["excluded_before_model_creation"], 1)
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 0)
        self.assertIsNone(report["methods"]["candidate_isolation_forest"]["f1_score"])

    def test_model_activated_after_fault_is_not_reported_as_live_result(self):
        DetectorModel.objects.filter(pk=self.active.pk).update(activated_at=self.start + timedelta(hours=3))
        report = self.report()
        self.assertEqual(report["experiment_support"]["excluded_before_model_creation"], 1)
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 0)

    def test_new_candidate_is_scored_in_memory_without_persisting_decisions(self):
        candidate = DetectorModel.objects.create(
            environment="local", service="orders-api", status=DetectorModel.Status.TRAINED,
            detector_type="isolation_forest", detector_version="1.5.0", model_version="unscored-candidate",
            feature_schema_version="features.v2", configuration={}, feature_names=["latency_p95_ms"],
            sample_count=100, trained_from=self.start - timedelta(days=3),
            trained_until=self.start - timedelta(days=2), artifact_path="unused-candidate.joblib",
        )
        DetectorModel.objects.filter(pk=candidate.pk).update(created_at=self.start - timedelta(days=1))
        candidate.refresh_from_db()
        pipeline = Pipeline(steps=(
            ("imputer", SimpleImputer(strategy="median")),
            ("model", IsolationForest(n_estimators=10, random_state=42)),
        ))
        pipeline.fit([[80 + index] for index in range(20)])
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            joblib.dump({
                "model_version": candidate.model_version,
                "feature_schema_version": "features.v2",
                "feature_names": candidate.feature_names,
                "pipeline": pipeline, "score_threshold": 0.0,
            }, Path(directory) / candidate.artifact_path)
            before = DetectionDecision.objects.count()
            report = compare_service_experiments(
                service="orders-api", start=self.start, end=self.start + timedelta(days=1), candidate=candidate,
            )
        self.assertEqual(report["experiment_support"]["eligible_experiments"], 1)
        self.assertEqual(report["experiment_support"]["missing_decisions_by_method"]["candidate_isolation_forest"], 0)
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 3)
        self.assertEqual(report["methods"]["candidate_isolation_forest"]["evaluated_windows"], 3)
        self.assertEqual(report["clean_controls"]["common_windows"], 2)
        self.assertEqual(report["clean_controls"]["active_alerts"], 1)
        self.assertEqual(DetectionDecision.objects.count(), before)

    def test_incomplete_source_window_is_excluded_for_every_method(self):
        self.features[2].source_window_count = 4
        self.features[2].save(update_fields=["source_window_count"])
        report = self.report()
        self.assertEqual(report["experiment_support"]["evaluable_label_windows"], 3)
        self.assertEqual(report["experiment_support"]["complete_source_windows"], 2)
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 2)
        self.assertEqual(report["methods"]["active_isolation_forest"]["false_positive"], 0)

    def test_short_boundary_overlap_is_not_counted_as_fault_detection(self):
        self.experiment.started_at = self.start + timedelta(hours=2, minutes=4)
        self.experiment.duration_seconds = 60
        self.experiment.expires_at = self.start + timedelta(hours=2, minutes=5)
        self.experiment.save(update_fields=["started_at", "duration_seconds", "expires_at"])
        report = self.report()
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 2)
        self.assertEqual(report["experiment_support"]["experiments_with_common_fault_windows"], 0)
        self.assertIsNone(report["methods"]["active_isolation_forest"]["recall"])

    def test_database_load_effect_is_measured_by_query_count(self):
        self.experiment.fault_type = FaultExperiment.FaultType.DATABASE_LOAD
        self.experiment.parameters = {"query_count": 20}
        self.experiment.save(update_fields=["fault_type", "parameters"])
        TelemetryFeature.objects.filter(window_start=self.start + timedelta(hours=1, minutes=55)).update(
            db_query_p95_ms=2.3, db_query_count=300,
        )
        fault = self.features[1]
        label = GroundTruthWindow.objects.get(window_start=fault.window_start)
        rows = {fault.window_start: fault}

        fault.db_query_p95_ms, fault.db_query_count = 3.2, 1800
        self.assertTrue(_measured_fault_effect(self.experiment, [label], rows, rows))
        fault.db_query_count = 350
        self.assertFalse(_measured_fault_effect(self.experiment, [label], rows, rows))

    def test_injected_fault_without_measured_metric_change_is_inconclusive(self):
        baseline = TelemetryFeature.objects.get(
            schema_version="features.v2", service="orders-api",
            window_start=self.start + timedelta(hours=1, minutes=55),
        )
        baseline.latency_p95_ms = 800
        baseline.save(update_fields=["latency_p95_ms"])
        report = self.report()
        self.assertFalse(report["experiments"][0]["measured_effect_verified"])
        self.assertEqual(report["experiment_support"]["experiments_with_common_fault_windows"], 0)

    def test_v3_candidate_requires_same_complete_window_as_v2_active(self):
        candidate = DetectorModel.objects.create(
            environment="local", service="orders-api", status=DetectorModel.Status.TRAINED,
            detector_type="isolation_forest", detector_version="1.5.0", model_version="v3-candidate",
            feature_schema_version="features.v3", configuration={}, feature_names=["latency_p95_ms"],
            sample_count=100, trained_from=self.start - timedelta(days=3),
            trained_until=self.start - timedelta(days=2), artifact_path="v3-candidate.joblib",
        )
        DetectorModel.objects.filter(pk=candidate.pk).update(created_at=self.start - timedelta(days=1))
        candidate.refresh_from_db()
        for feature in self.features[:2]:
            TelemetryFeature.objects.create(
                schema_version="features.v3", environment="local", service="orders-api",
                window_start=feature.window_start, source_window_count=5,
                latency_p95_ms=90, feature_values={},
            )
        pipeline = Pipeline(steps=(
            ("imputer", SimpleImputer(strategy="median")),
            ("model", IsolationForest(n_estimators=10, random_state=42)),
        ))
        pipeline.fit([[80 + index] for index in range(20)])
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_ARTIFACT_DIR=directory):
            joblib.dump({
                "model_version": candidate.model_version,
                "feature_schema_version": "features.v3", "feature_names": candidate.feature_names,
                "pipeline": pipeline, "score_threshold": 0.0,
            }, Path(directory) / candidate.artifact_path)
            report = compare_service_experiments(
                service="orders-api", start=self.start, end=self.start + timedelta(days=1), candidate=candidate,
            )
        self.assertEqual(report["experiment_support"]["complete_source_windows"], 2)
        self.assertEqual(report["experiment_support"]["common_decision_windows"], 2)
        self.assertEqual(report["experiment_support"]["missing_decisions_by_method"]["candidate_isolation_forest"], 0)
