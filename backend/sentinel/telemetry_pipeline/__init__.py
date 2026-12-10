"""Telemetry pipeline: raw events, minute aggregates, feature windows and quality.

Stages run in this order: `storage` keeps raw events and aggregates each minute,
`features` builds five-minute windows from those aggregates, and `quality` reports
which windows are complete. `schema` holds the shared feature contract.
"""

from .schema import (
    FEATURE_SCHEMA_V1,
    FEATURE_SCHEMA_V2,
    FEATURE_SCHEMA_V3,
    FEATURE_SCHEMA_VERSION,
    FEATURE_WINDOW_MINUTES,
    FEATURE_V2_LAG_WINDOWS,
    FEATURE_V2_ROLLING_WINDOWS,
    SERVICE_DEPENDENCIES,
    BASE_FEATURE_FIELDS,
    EXTRA_FEATURE_FIELDS,
    QUEUE_EVENT_COUNTERS,
    DEPENDENCY_SUMMARY_FIELDS,
    FEATURE_METRICS,
    feature_v2_names,
    FEATURE_V2_NAMES,
)
from .storage import (
    dimension_fingerprint,
    persist_metric_events,
    percentile,
    aggregate_minute,
    completed_minute_start,
    purge_expired_events,
)
from .features import (
    feature_window_start,
    build_feature_v2_values,
    materialize_feature_window,
    materialize_corrected_queue_window,
    backfill_feature_windows,
)
from .quality import (
    feature_data_quality_report,
)

__all__ = [
    "FEATURE_SCHEMA_V1",
    "FEATURE_SCHEMA_V2",
    "FEATURE_SCHEMA_V3",
    "FEATURE_SCHEMA_VERSION",
    "FEATURE_WINDOW_MINUTES",
    "FEATURE_V2_LAG_WINDOWS",
    "FEATURE_V2_ROLLING_WINDOWS",
    "SERVICE_DEPENDENCIES",
    "BASE_FEATURE_FIELDS",
    "EXTRA_FEATURE_FIELDS",
    "QUEUE_EVENT_COUNTERS",
    "DEPENDENCY_SUMMARY_FIELDS",
    "FEATURE_METRICS",
    "feature_v2_names",
    "FEATURE_V2_NAMES",
    "dimension_fingerprint",
    "persist_metric_events",
    "percentile",
    "aggregate_minute",
    "completed_minute_start",
    "purge_expired_events",
    "feature_window_start",
    "build_feature_v2_values",
    "materialize_feature_window",
    "materialize_corrected_queue_window",
    "backfill_feature_windows",
    "feature_data_quality_report",
]
