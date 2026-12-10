"""Real-event gap repair and complete-window freshness checks."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4
from unittest.mock import patch

from django.test import TestCase

from sentinel.telemetry_pipeline.recovery import repair_report
from sentinel.models import TelemetryAggregate, TelemetryEvent, TelemetryFeature
from sentinel.tasks import recover_recent_local_telemetry


class LocalTelemetryRepairTests(TestCase):
    start = datetime(2026, 11, 28, 6, 0, tzinfo=UTC)

    def event(self, minute):
        return TelemetryEvent.objects.create(
            event_id=uuid4(), schema_version="telemetry.v1",
            observed_at=self.start + timedelta(minutes=minute, seconds=10),
            environment="local", service="inventory-api", instance="api-1",
            metric_name="http.server.duration", metric_value=50.0,
            unit="ms", dimensions={}, dimensions_fingerprint="test",
        )

    def test_repair_uses_real_source_minutes_and_is_idempotent(self):
        end = self.start + timedelta(minutes=5)
        for minute in (0, 1, 2):
            self.event(minute)
        preview = repair_report(start=self.start, end=end, apply=False)
        self.assertEqual(preview["incomplete_aggregate_minutes"], 3)
        self.assertFalse(TelemetryAggregate.objects.exists())
        self.assertFalse(TelemetryFeature.objects.exists())

        first = repair_report(start=self.start, end=end, apply=True)
        partial = TelemetryFeature.objects.get(
            schema_version="features.v2", environment="local", service="inventory-api",
        )
        self.assertEqual(first["feature_rows_updated"], 1)
        self.assertEqual(partial.source_window_count, 3)

        for minute in (3, 4):
            self.event(minute)
        second = repair_report(start=self.start, end=end, apply=True)
        partial.refresh_from_db()
        self.assertEqual(second["feature_rows_updated"], 1)
        self.assertEqual(partial.source_window_count, 5)
        saved_at = partial.materialized_at

        third = repair_report(start=self.start, end=end, apply=True)
        partial.refresh_from_db()
        self.assertEqual(third["incomplete_aggregate_minutes"], 0)
        self.assertEqual(third["feature_rows_updated"], 0)
        self.assertEqual(partial.materialized_at, saved_at)

    def test_sparse_real_events_never_become_complete_features(self):
        self.event(0)
        result = repair_report(
            start=self.start, end=self.start + timedelta(minutes=5), apply=True,
        )
        self.assertEqual(result["sparse_windows_without_three_source_minutes"], 1)
        self.assertFalse(TelemetryFeature.objects.exists())

    @patch("sentinel.tasks.timezone.now")
    def test_periodic_recovery_replays_retained_real_events_idempotently(self, now):
        now.return_value = self.start + timedelta(minutes=7, seconds=30)
        for minute in range(5):
            self.event(minute)
        first = recover_recent_local_telemetry()
        self.assertEqual(first["status"], "complete")
        self.assertEqual(first["incomplete_aggregate_minutes"], 5)
        self.assertEqual(first["feature_rows_updated"], 1)
        second = recover_recent_local_telemetry()
        self.assertEqual(second["incomplete_aggregate_minutes"], 0)
        self.assertEqual(second["feature_rows_updated"], 0)
        self.assertEqual(TelemetryFeature.objects.get(service="inventory-api", schema_version="features.v2").source_window_count, 5)
