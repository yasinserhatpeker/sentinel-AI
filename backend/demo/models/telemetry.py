"""Raw telemetry, minute aggregates, feature windows, allowlisted log/span evidence and deployments."""

import uuid

from django.db import models

from ..workspaces.scope import WorkspaceOwned


class TelemetryEvent(WorkspaceOwned):
    """Local synthetic raw metric telemetry, retained for 30 days."""

    event_id = models.UUIDField(primary_key=True, editable=False)
    schema_version = models.CharField(max_length=32)
    observed_at = models.DateTimeField()
    ingested_at = models.DateTimeField(auto_now_add=True)
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    instance = models.CharField(max_length=96)
    deployment_id = models.CharField(max_length=96, blank=True)
    trace_id = models.CharField(max_length=64, blank=True)
    metric_name = models.CharField(max_length=128)
    metric_value = models.FloatField()
    unit = models.CharField(max_length=32, blank=True)
    dimensions = models.JSONField(default=dict)
    dimensions_fingerprint = models.CharField(max_length=64)

    class Meta:
        ordering = ("observed_at", "event_id")
        indexes = [
            models.Index(fields=("observed_at", "environment", "service", "metric_name")),
        ]


class TelemetryAggregate(WorkspaceOwned):
    """One-minute local telemetry summary derived from raw metric events."""

    window_start = models.DateTimeField()
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    instance = models.CharField(max_length=96)
    deployment_id = models.CharField(max_length=96, blank=True)
    metric_name = models.CharField(max_length=128)
    unit = models.CharField(max_length=32, blank=True)
    dimensions_fingerprint = models.CharField(max_length=64)
    event_count = models.PositiveIntegerField()
    minimum = models.FloatField()
    maximum = models.FloatField()
    average = models.FloatField()
    last_value = models.FloatField()
    p50 = models.FloatField()
    p95 = models.FloatField()
    p99 = models.FloatField()
    calculated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=(
                    "workspace",
                    "window_start",
                    "environment",
                    "service",
                    "instance",
                    "deployment_id",
                    "metric_name",
                    "unit",
                    "dimensions_fingerprint",
                ),
                name="unique_telemetry_aggregate_window_scope",
            ),
        ]
        indexes = [
            models.Index(fields=("window_start", "environment", "service", "metric_name")),
        ]


class TelemetryFeature(WorkspaceOwned):
    """Five-minute aggregate-only ML feature vector retained in the local database.

    ``feature_values`` is empty for the preserved ``features.v1`` contract.  Newer
    schemas use a fixed, versioned key allowlist rather than arbitrary telemetry
    dimensions, keeping dependency and time-series context bounded.
    """

    schema_version = models.CharField(max_length=32, default="features.v1")
    window_start = models.DateTimeField()
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    source_window_count = models.PositiveSmallIntegerField(default=0)
    request_count = models.FloatField(null=True, blank=True)
    error_rate = models.FloatField(null=True, blank=True)
    latency_p95_ms = models.FloatField(null=True, blank=True)
    cpu_average = models.FloatField(null=True, blank=True)
    memory_average_mb = models.FloatField(null=True, blank=True)
    db_query_p95_ms = models.FloatField(null=True, blank=True)
    # Database calls in the window; outside the v2 lag/rolling contract.
    db_query_count = models.FloatField(null=True, blank=True)
    queue_depth_max = models.FloatField(null=True, blank=True)
    queue_oldest_age_max_seconds = models.FloatField(null=True, blank=True)
    queue_enqueue_count = models.FloatField(null=True, blank=True)
    queue_dequeue_count = models.FloatField(null=True, blank=True)
    failed_task_count = models.FloatField(null=True, blank=True)
    feature_values = models.JSONField(default=dict, blank=True)
    materialized_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("workspace", "schema_version", "window_start", "environment", "service"),
                name="unique_telemetry_feature_window_scope",
            ),
        ]
        indexes = [
            models.Index(fields=("window_start", "environment", "service")),
        ]


class TechnicalEvidence(WorkspaceOwned):
    """Allowlisted request log or span metadata; no raw message or attributes."""

    class Kind(models.TextChoices):
        LOG = "log", "Log"
        SPAN = "span", "Span"

    event_id = models.UUIDField(primary_key=True, editable=False)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    observed_at = models.DateTimeField()
    ingested_at = models.DateTimeField(auto_now_add=True)
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    deployment_id = models.CharField(max_length=96, blank=True)
    trace_id = models.CharField(max_length=32, blank=True)
    correlation_id = models.UUIDField(null=True, blank=True)
    event_code = models.CharField(max_length=48)
    severity = models.CharField(max_length=12, blank=True)
    duration_ms = models.FloatField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=("environment", "service", "observed_at"))]


class DeploymentEvent(WorkspaceOwned):
    """A release of one service version, sent by the customer's pipeline or a demo service on start."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.UUIDField()
    deployed_at = models.DateTimeField()
    ingested_at = models.DateTimeField(auto_now_add=True)
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    deployment_id = models.CharField(max_length=96)
    commit = models.CharField(max_length=40, blank=True)
    description = models.CharField(max_length=160, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("workspace", "event_id"), name="unique_deployment_event"),
        ]
        indexes = [models.Index(fields=("workspace", "environment", "service", "deployed_at"))]
