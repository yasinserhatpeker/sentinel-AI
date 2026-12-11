from datetime import datetime, timedelta
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from sentinel.tests.helpers import seed_demo_service_map
from sentinel.models import TelemetryAggregate, TelemetryEvent, TelemetryFeature
from sentinel.telemetry_pipeline import (
    FEATURE_SCHEMA_V1,
    FEATURE_SCHEMA_V2,
    FEATURE_SCHEMA_V3,
    FEATURE_V2_NAMES,
    backfill_feature_windows,
    feature_data_quality_report,
    feature_window_start,
    materialize_feature_window,
    purge_expired_events,
)


class TelemetryFeaturePipelineTests(TestCase):
    def setUp(self) -> None:
        self.window = feature_window_start(timezone.now().replace(second=0, microsecond=0))
        seed_demo_service_map()

    def aggregate(
        self,
        service: str,
        minute: int,
        metric: str,
        value: float,
        *,
        count: int = 1,
        window: datetime | None = None,
    ) -> None:
        timestamp = (window or self.window) + timedelta(minutes=minute)
        TelemetryAggregate.objects.create(
            window_start=timestamp,
            environment="local",
            service=service,
            instance=f"{service}-1",
            deployment_id="compose-local",
            metric_name=metric,
            unit="ms",
            dimensions_fingerprint=f"{service}-{minute}-{metric}",
            event_count=count,
            minimum=value,
            maximum=value,
            average=value,
            last_value=value,
            p50=value,
            p95=value,
            p99=value,
        )

    def test_feature_window_is_deterministic_and_scoped_to_environment_service(self) -> None:
        self.aggregate("orders-api", 0, "http.server.request_count", 1.0, count=4)
        self.aggregate("orders-api", 0, "http.server.error_rate", 0.25, count=4)
        self.aggregate("orders-api", 1, "http.server.duration", 120.0)
        self.aggregate("orders-api", 2, "http.server.duration", 210.0)
        self.aggregate("orders-api", 3, "runtime.cpu.usage", 30.0, count=2)
        self.aggregate("orders-api", 4, "runtime.cpu.usage", 50.0, count=2)
        self.aggregate("orders-api", 4, "queue.depth", 6.0)
        self.aggregate("payments-api", 0, "http.server.duration", 999.0)

        created = materialize_feature_window(self.window)
        feature = TelemetryFeature.objects.get(
            schema_version=FEATURE_SCHEMA_V1,
            environment="local",
            service="orders-api",
            window_start=self.window,
        )

        self.assertEqual(created, 2)
        self.assertEqual(feature.schema_version, FEATURE_SCHEMA_V1)
        self.assertEqual(feature.source_window_count, 5)
        self.assertEqual(feature.request_count, 4.0)
        self.assertEqual(feature.error_rate, 0.25)
        self.assertEqual(feature.latency_p95_ms, 210.0)
        self.assertEqual(feature.cpu_average, 40.0)
        self.assertEqual(feature.queue_depth_max, 6.0)

    def test_backfill_is_idempotent_for_existing_feature_windows(self) -> None:
        self.aggregate("orders-api", 0, "http.server.duration", 125.0)
        start = self.window.isoformat()
        end = (self.window + timedelta(minutes=4)).isoformat()

        first = backfill_feature_windows(datetime.fromisoformat(start), datetime.fromisoformat(end))
        second = backfill_feature_windows(datetime.fromisoformat(start), datetime.fromisoformat(end))

        self.assertEqual(first, 1)
        self.assertEqual(second, 1)
        self.assertEqual(TelemetryFeature.objects.count(), 3)

    def test_raw_retention_does_not_remove_aggregate_or_feature_rows(self) -> None:
        self.aggregate("orders-api", 0, "http.server.duration", 125.0)
        materialize_feature_window(self.window)
        event = TelemetryEvent.objects.create(
            event_id=uuid4(), schema_version="telemetry.v1", observed_at=self.window,
            environment="local", service="orders-api", instance="orders-api-1", deployment_id="compose-local",
            trace_id="trace", metric_name="http.server.duration", metric_value=125.0, unit="ms",
            dimensions={}, dimensions_fingerprint="expired-event",
        )
        TelemetryEvent.objects.filter(pk=event.pk).update(ingested_at=timezone.now() - timedelta(days=31))

        deleted = purge_expired_events()

        self.assertEqual(deleted, 1)
        self.assertFalse(TelemetryEvent.objects.exists())
        self.assertEqual(TelemetryAggregate.objects.count(), 1)
        self.assertEqual(TelemetryFeature.objects.count(), 3)

    def test_v3_keeps_queue_peak_when_minute_ends_at_zero(self) -> None:
        self.aggregate("reporting-worker", 0, "queue.depth", 0.0)
        self.aggregate("reporting-worker", 0, "queue.oldest_message_age", 0.0)
        for metric, peak in (("queue.depth", 10.0), ("queue.oldest_message_age", 6.0)):
            row = TelemetryAggregate.objects.get(metric_name=metric)
            row.maximum = peak
            row.save(update_fields=("maximum",))

        materialize_feature_window(self.window)

        v2 = TelemetryFeature.objects.get(schema_version=FEATURE_SCHEMA_V2, service="reporting-worker")
        v3 = TelemetryFeature.objects.get(schema_version=FEATURE_SCHEMA_V3, service="reporting-worker")
        self.assertEqual((v2.queue_depth_max, v2.queue_oldest_age_max_seconds), (0.0, 0.0))
        self.assertEqual((v3.queue_depth_max, v3.queue_oldest_age_max_seconds), (10.0, 6.0))
        self.assertEqual(set(v3.feature_values), set(FEATURE_V2_NAMES))

    def test_queue_counters_are_zero_only_when_the_service_reported_queue_metrics(self) -> None:
        self.aggregate("reporting-worker", 0, "queue.depth", 0.0)
        self.aggregate("reporting-worker", 1, "queue.enqueue_rate", 1.0, count=3)
        self.aggregate("orders-api", 0, "http.server.duration", 40.0)

        materialize_feature_window(self.window)

        for schema in (FEATURE_SCHEMA_V1, FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3):
            worker = TelemetryFeature.objects.get(schema_version=schema, service="reporting-worker")
            orders = TelemetryFeature.objects.get(schema_version=schema, service="orders-api")
            self.assertEqual(
                (worker.queue_enqueue_count, worker.queue_dequeue_count, worker.failed_task_count),
                (3.0, 0.0, 0.0),
            )
            self.assertEqual(
                (orders.queue_enqueue_count, orders.queue_dequeue_count, orders.failed_task_count),
                (None, None, None),
            )

    def test_failed_tasks_are_counted_when_reported(self) -> None:
        self.aggregate("reporting-worker", 0, "queue.depth", 0.0)
        self.aggregate("reporting-worker", 2, "queue.failed_task_count", 1.0, count=7)

        materialize_feature_window(self.window)

        v3 = TelemetryFeature.objects.get(schema_version=FEATURE_SCHEMA_V3, service="reporting-worker")
        self.assertEqual(v3.failed_task_count, 7.0)

    def test_database_query_count_is_the_window_total_and_reaches_v3(self) -> None:
        self.aggregate("inventory-api", 0, "db.query.duration", 3.0, count=40)
        self.aggregate("inventory-api", 3, "db.query.duration", 4.0, count=60)

        materialize_feature_window(self.window)

        for schema in (FEATURE_SCHEMA_V1, FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3):
            feature = TelemetryFeature.objects.get(schema_version=schema, service="inventory-api")
            self.assertEqual(feature.db_query_count, 100.0)
            self.assertNotIn("lag_5m.db_query_count", feature.feature_values)

    def test_database_query_count_is_unknown_without_database_metrics(self) -> None:
        self.aggregate("orders-api", 0, "http.server.duration", 40.0)

        materialize_feature_window(self.window)

        feature = TelemetryFeature.objects.get(schema_version=FEATURE_SCHEMA_V3, service="orders-api")
        self.assertIsNone(feature.db_query_count)

    def test_feature_v2_adds_time_lag_rolling_and_dependency_context(self) -> None:
        for offset, latency in ((-15, 100.0), (-10, 120.0), (-5, 140.0)):
            historical_window = self.window + timedelta(minutes=offset)
            self.aggregate("orders-api", 0, "http.server.duration", latency, window=historical_window)
            self.aggregate("orders-api", 0, "http.server.error_rate", 0.01, window=historical_window)
            materialize_feature_window(historical_window)

        self.aggregate("orders-api", 0, "http.server.duration", 160.0)
        self.aggregate("orders-api", 0, "http.server.error_rate", 0.02)
        self.aggregate("payments-api", 0, "http.server.duration", 220.0)
        self.aggregate("payments-api", 0, "http.server.error_rate", 0.05)

        materialize_feature_window(self.window)
        orders = TelemetryFeature.objects.get(
            schema_version=FEATURE_SCHEMA_V2,
            environment="local",
            service="orders-api",
            window_start=self.window,
        )
        payments = TelemetryFeature.objects.get(
            schema_version=FEATURE_SCHEMA_V2,
            environment="local",
            service="payments-api",
            window_start=self.window,
        )

        self.assertEqual(set(orders.feature_values), set(FEATURE_V2_NAMES))
        self.assertEqual(len(orders.feature_values), len(FEATURE_V2_NAMES))
        self.assertEqual(orders.feature_values["lag_5m.latency_p95_ms"], 140.0)
        self.assertEqual(orders.feature_values["rolling_15m.latency_p95_ms.mean"], 120.0)
        self.assertEqual(orders.feature_values["rolling_15m.latency_p95_ms.min"], 100.0)
        self.assertEqual(orders.feature_values["rolling_15m.latency_p95_ms.max"], 140.0)
        self.assertIsNotNone(orders.feature_values["time.hour_sin"])
        self.assertEqual(payments.feature_values["dependency.upstream.service_count"], 1.0)
        self.assertEqual(payments.feature_values["dependency.upstream.latency_p95_ms.mean"], 160.0)
        self.assertEqual(payments.feature_values["dependency.upstream.latency_delta_ms"], 60.0)

    def test_feature_v2_does_not_read_future_windows(self) -> None:
        previous = self.window - timedelta(minutes=5)
        future = self.window + timedelta(minutes=5)
        self.aggregate("orders-api", 0, "http.server.duration", 100.0, window=previous)
        materialize_feature_window(previous)
        self.aggregate("orders-api", 0, "http.server.duration", 9999.0, window=future)
        self.aggregate("orders-api", 0, "http.server.duration", 150.0)

        materialize_feature_window(self.window)
        feature = TelemetryFeature.objects.get(
            schema_version=FEATURE_SCHEMA_V2,
            environment="local",
            service="orders-api",
            window_start=self.window,
        )

        self.assertEqual(feature.latency_p95_ms, 150.0)
        self.assertEqual(feature.feature_values["lag_5m.latency_p95_ms"], 100.0)
        self.assertEqual(feature.feature_values["rolling_15m.latency_p95_ms.max"], 100.0)

    def test_feature_quality_report_is_bounded_and_reports_gaps_and_missingness(self) -> None:
        self.aggregate("orders-api", 0, "http.server.duration", 100.0)
        materialize_feature_window(self.window)
        later = self.window + timedelta(minutes=10)
        self.aggregate("orders-api", 0, "http.server.duration", 120.0, window=later)
        materialize_feature_window(later)

        report = feature_data_quality_report(
            environment="local",
            service="orders-api",
            start=self.window,
            end=self.window + timedelta(minutes=15),
        )

        self.assertEqual(report["schema_version"], FEATURE_SCHEMA_V2)
        self.assertEqual(report["sample_count"], 2)
        self.assertEqual(report["expected_window_count"], 3)
        self.assertEqual(report["duplicate_window_count"], 0)
        self.assertEqual(report["sequence_gap_count"], 1)
        self.assertEqual(report["sequence_gaps"], [(self.window + timedelta(minutes=5)).isoformat()])
        self.assertEqual(report["missing_value_count"]["lag_5m.request_count"], 2)

    def test_feature_quality_report_rejects_unbounded_range(self) -> None:
        with self.assertRaisesMessage(ValueError, "feature_quality_range_too_large"):
            feature_data_quality_report(
                environment="local",
                service="orders-api",
                start=self.window,
                end=self.window + timedelta(days=91),
            )
