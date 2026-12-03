"""Read-only feature audit contract."""

import io
import json
from datetime import UTC, datetime, timedelta

from django.core.management import call_command
from django.test import TestCase

from demo.models import DetectorModel, TelemetryFeature


class ModelFeatureAuditTests(TestCase):
    def test_reports_gaps_missing_fields_traffic_and_actual_fit_preview(self):
        start = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
        for index in range(12):
            if index == 2:
                continue
            minute = index * 5
            source_count = 2 if index == 1 else 5
            request_count = 99 if index == 1 else 10 + index
            latency = 100 + (index % 3) * 10
            TelemetryFeature.objects.create(
                schema_version="features.v2", environment="local", service="orders-api",
                window_start=start + timedelta(minutes=minute),
                source_window_count=source_count, request_count=request_count,
                error_rate=0.0, latency_p95_ms=latency, feature_values={},
            )
        DetectorModel.objects.create(
            environment="local", service="orders-api", status=DetectorModel.Status.ACTIVE,
            detector_type="isolation_forest", detector_version="1.0.0", model_version="old-model",
            feature_schema_version="features.v2", configuration={}, feature_names=["request_count", "latency_p95_ms"],
            sample_count=50, trained_from=start - timedelta(days=2), trained_until=start - timedelta(days=1),
            artifact_path="unused.joblib",
        )

        output = io.StringIO()
        call_command(
            "model_feature_audit", start=start.isoformat(),
            end=(start + timedelta(minutes=60)).isoformat(), service=["orders-api"], stdout=output,
        )
        report = json.loads(output.getvalue())[0]

        self.assertEqual(report["data_quality"]["expected_windows"], 12)
        self.assertEqual(report["data_quality"]["materialized_windows"], 11)
        self.assertEqual(report["data_quality"]["missing_windows"], 1)
        self.assertEqual(report["data_quality"]["complete_source_windows"], 10)
        self.assertEqual(report["training_split"]["fit_rows"], 10)
        self.assertEqual(report["data_quality"]["candidate_feature_missing_in_raw"]["db_query_p95_ms"], 11)
        self.assertEqual(report["data_quality"]["candidate_feature_missing_in_fit"]["request_count"], 0)
        self.assertEqual(report["traffic_periods_6h"][0]["request_count_median"], 17)
        self.assertEqual(report["traffic_periods_6h"][0]["eligible_windows"], 10)
        self.assertEqual(report["active_model"]["model_version"], "old-model")
        self.assertEqual(report["fit_feature_preview"]["selected_feature_names"], ["request_count", "latency_p95_ms"])
        reasons = {item["name"]: item["reason"] for item in report["fit_feature_preview"]["candidate_features"]}
        self.assertEqual(reasons["request_count"], "selected")
        self.assertEqual(reasons["db_query_p95_ms"], "observed_below_80_percent_or_10_rows")
        self.assertEqual(reasons["time.hour_sin"], "time_span_below_24h")
        self.assertEqual(DetectorModel.objects.count(), 1)

    def test_does_not_mix_service_scopes(self):
        start = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
        TelemetryFeature.objects.create(
            schema_version="features.v2", environment="local", service="payments-api",
            window_start=start, source_window_count=5, request_count=50, error_rate=0,
        )
        output = io.StringIO()
        call_command(
            "model_feature_audit", start=start.isoformat(),
            end=(start + timedelta(minutes=5)).isoformat(), service=["orders-api"], stdout=output,
        )
        report = json.loads(output.getvalue())[0]
        self.assertEqual(report["data_quality"]["materialized_windows"], 0)
        self.assertEqual(report["traffic_periods_6h"], [])
