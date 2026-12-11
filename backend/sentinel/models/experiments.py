"""Controlled fault experiments, ground truth windows and detector evaluations."""

import uuid

from django.conf import settings
from django.db import models

from ..workspaces.scope import WorkspaceOwned


class FaultExperiment(WorkspaceOwned):
    """Audited, bounded local fault lifecycle retained for reproducible experiments."""

    class FaultType(models.TextChoices):
        HIGH_LATENCY = "high_latency", "High latency"
        ERROR_BURST = "error_burst", "Error burst"
        DATABASE_SLOWDOWN = "database_slowdown", "Database slowdown"
        QUEUE_BACKLOG = "queue_backlog", "Queue backlog"
        CPU_SPIKE = "cpu_spike", "CPU spike"
        DATABASE_LOAD = "database_load", "Database query load"
        MEMORY_PRESSURE = "memory_pressure", "Memory pressure"
        TASK_FAILURE = "task_failure", "Task failure"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        RECOVERING = "recovering", "Recovering"
        COMPLETED = "completed", "Completed"
        STOPPED = "stopped", "Stopped"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    environment = models.CharField(max_length=32, default="local")
    service = models.CharField(max_length=96)
    fault_type = models.CharField(max_length=32, choices=FaultType.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    parameters = models.JSONField(default=dict)
    duration_seconds = models.PositiveSmallIntegerField()
    seed = models.PositiveIntegerField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="fault_experiments")
    repeated_from = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    recovery_until = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=96, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=("environment", "service", "status")),
            models.Index(fields=("expires_at", "status")),
        ]


class GroundTruthWindow(WorkspaceOwned):
    """Synthetic experiment labels retained with derived local telemetry."""

    class Label(models.TextChoices):
        NORMAL = "normal", "Normal"
        FAULT_ACTIVE = "fault_active", "Fault active"
        RECOVERING = "recovering", "Recovering"

    experiment = models.ForeignKey(FaultExperiment, on_delete=models.CASCADE, related_name="ground_truth_windows")
    environment = models.CharField(max_length=32, default="local")
    service = models.CharField(max_length=96)
    window_start = models.DateTimeField()
    label = models.CharField(max_length=16, choices=Label.choices)
    fault_severity = models.FloatField()
    materialized_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("experiment", "service", "window_start"),
                name="unique_ground_truth_experiment_window",
            ),
        ]
        indexes = [models.Index(fields=("environment", "service", "window_start"))]


class DetectorEvaluation(WorkspaceOwned):
    """Reproducible detector quality metrics for one bounded local experiment."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    experiment = models.ForeignKey(FaultExperiment, on_delete=models.CASCADE, related_name="evaluations")
    detector_type = models.CharField(max_length=32)
    detector_version = models.CharField(max_length=32)
    configuration_version = models.CharField(max_length=64)
    model_version = models.CharField(max_length=64, blank=True)
    true_positive = models.PositiveIntegerField(default=0)
    false_positive = models.PositiveIntegerField(default=0)
    true_negative = models.PositiveIntegerField(default=0)
    false_negative = models.PositiveIntegerField(default=0)
    precision = models.FloatField()
    recall = models.FloatField()
    f1_score = models.FloatField()
    false_positive_rate = models.FloatField()
    detection_delay_seconds = models.FloatField(null=True, blank=True)
    recovery_delay_seconds = models.FloatField(null=True, blank=True)
    evaluated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("experiment", "detector_type", "detector_version", "configuration_version", "model_version"),
                name="unique_detector_evaluation_identity",
            ),
        ]


class FaultTarget(models.Model):
    """A service of a demo project that accepts signed fault-control requests.

    Registered from the demo system's own file (``load_fault_targets``), never from the API,
    and only for the demo project. No secret is stored: requests are signed with
    ``SENTINEL_FAULT_CONTROL_SECRET`` from the environment.
    """

    workspace = models.ForeignKey("sentinel.Workspace", on_delete=models.CASCADE, related_name="fault_targets")
    service = models.CharField(max_length=96)
    control_url = models.URLField(max_length=200)
    fault_types = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("service",)
        constraints = [
            models.UniqueConstraint(fields=("workspace", "service"), name="unique_fault_target"),
        ]
