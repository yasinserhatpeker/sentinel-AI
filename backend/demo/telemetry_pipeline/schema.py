"""Feature schema versions, field lists and the features.v2 name contract."""


from __future__ import annotations





FEATURE_SCHEMA_V1 = "features.v1"
FEATURE_SCHEMA_V2 = "features.v2"
FEATURE_SCHEMA_V3 = "features.v3"
FEATURE_SCHEMA_VERSION = FEATURE_SCHEMA_V1
FEATURE_WINDOW_MINUTES = 5
FEATURE_V2_LAG_WINDOWS = (1, 2, 3)
FEATURE_V2_ROLLING_WINDOWS = (3, 6, 12)
SERVICE_DEPENDENCIES = (
    ("orders-api", "payments-api"),
    ("payments-api", "inventory-api"),
    ("inventory-api", "notifications-api"),
    ("notifications-api", "reporting-worker"),
)
BASE_FEATURE_FIELDS = (
    "request_count",
    "error_rate",
    "latency_p95_ms",
    "cpu_average",
    "memory_average_mb",
    "db_query_p95_ms",
    "queue_depth_max",
    "queue_oldest_age_max_seconds",
    "queue_enqueue_count",
    "queue_dequeue_count",
    "failed_task_count",
)
# Window columns that are not part of the features.v2 lag/rolling name contract.
EXTRA_FEATURE_FIELDS = ("db_query_count",)
# Counters reported only when something happens. With any queue metric from the
# service in the window, a missing counter means zero, not unknown.
QUEUE_EVENT_COUNTERS = {
    "queue_enqueue_count": "queue.enqueue_rate",
    "queue_dequeue_count": "queue.dequeue_rate",
    "failed_task_count": "queue.failed_task_count",
}
DEPENDENCY_SUMMARY_FIELDS = (
    "request_count",
    "error_rate",
    "latency_p95_ms",
    "queue_depth_max",
)
FEATURE_METRICS = {
    "http.server.request_count",
    "http.server.error_rate",
    "http.server.duration",
    "runtime.cpu.usage",
    "runtime.memory.usage",
    "db.query.duration",
    "queue.depth",
    "queue.oldest_message_age",
    "queue.enqueue_rate",
    "queue.dequeue_rate",
    "queue.failed_task_count",
}


def feature_v2_names() -> tuple[str, ...]:
    """Return the immutable, cardinality-safe ``features.v2`` key contract."""

    names = [
        "time.hour_sin",
        "time.hour_cos",
        "time.weekday_sin",
        "time.weekday_cos",
    ]
    for lag_windows in FEATURE_V2_LAG_WINDOWS:
        lag_minutes = lag_windows * FEATURE_WINDOW_MINUTES
        names.extend(f"lag_{lag_minutes}m.{field}" for field in BASE_FEATURE_FIELDS)
    for rolling_windows in FEATURE_V2_ROLLING_WINDOWS:
        rolling_minutes = rolling_windows * FEATURE_WINDOW_MINUTES
        for field in BASE_FEATURE_FIELDS:
            names.extend(
                (
                    f"rolling_{rolling_minutes}m.{field}.mean",
                    f"rolling_{rolling_minutes}m.{field}.std",
                    f"rolling_{rolling_minutes}m.{field}.min",
                    f"rolling_{rolling_minutes}m.{field}.max",
                )
            )
    for direction in ("upstream", "downstream"):
        names.append(f"dependency.{direction}.service_count")
        for field in DEPENDENCY_SUMMARY_FIELDS:
            names.extend(
                (
                    f"dependency.{direction}.{field}.mean",
                    f"dependency.{direction}.{field}.max",
                )
            )
    names.extend(
        (
            "dependency.upstream.latency_delta_ms",
            "dependency.downstream.latency_delta_ms",
            "dependency.upstream.error_rate_delta",
            "dependency.downstream.error_rate_delta",
        )
    )
    return tuple(names)


FEATURE_V2_NAMES = feature_v2_names()
