"""Detector decisions, trained model records and sequence journals."""

import uuid

from django.db import models

from ..workspaces.scope import WorkspaceOwned

from .telemetry import TelemetryFeature


class DetectionDecision(WorkspaceOwned):
    """Traceable detector output retained with local derived telemetry."""

    class Severity(models.TextChoices):
        NORMAL = "normal", "Normal"
        WARNING = "warning", "Warning"
        CRITICAL = "critical", "Critical"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    feature = models.ForeignKey(TelemetryFeature, on_delete=models.PROTECT, related_name="detection_decisions")
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    detector_type = models.CharField(max_length=32)
    detector_version = models.CharField(max_length=32)
    configuration_version = models.CharField(max_length=64)
    model_version = models.CharField(max_length=64, blank=True)
    score = models.FloatField(null=True, blank=True)
    normalized_score = models.FloatField(null=True, blank=True)
    threshold = models.FloatField(null=True, blank=True)
    is_anomaly = models.BooleanField(default=False)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.NORMAL)
    reasons = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=(
                    "feature",
                    "detector_type",
                    "detector_version",
                    "configuration_version",
                    "model_version",
                ),
                name="unique_detector_decision_identity",
            ),
        ]
        indexes = [
            models.Index(fields=("environment", "service", "created_at")),
            models.Index(fields=("is_anomaly", "created_at")),
        ]


class DetectorModel(WorkspaceOwned):
    """Versioned local model metadata; binary artifacts live outside source control."""

    class Status(models.TextChoices):
        TRAINED = "trained", "Trained"
        ACTIVE = "active", "Active"
        RETIRED = "retired", "Retired"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    model_version = models.CharField(max_length=64, unique=True)
    detector_type = models.CharField(max_length=32, default="isolation_forest")
    detector_version = models.CharField(max_length=32)
    feature_schema_version = models.CharField(max_length=32, default="features.v2")
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.TRAINED)
    configuration = models.JSONField(default=dict)
    feature_names = models.JSONField(default=list)
    sample_count = models.PositiveIntegerField()
    trained_from = models.DateTimeField()
    trained_until = models.DateTimeField()
    artifact_path = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=("environment", "service", "status")),
            models.Index(fields=("detector_type", "created_at")),
        ]


class SequenceJournal(WorkspaceOwned):
    """LSTM-ready ordered feature references; source feature values are not duplicated."""

    class Split(models.TextChoices):
        TRAIN = "train", "Train"
        VALIDATION = "validation", "Validation"
        TEST = "test", "Test"

    schema_version = models.CharField(max_length=32, default="sequence.v1")
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    window_end = models.DateTimeField()
    sequence_length = models.PositiveSmallIntegerField(default=12)
    feature_ids = models.JSONField(default=list)
    target_is_anomaly = models.BooleanField(default=False)
    split = models.CharField(max_length=16, choices=Split.choices)
    materialized_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("workspace", "schema_version", "environment", "service", "window_end"),
                name="unique_sequence_journal_window",
            ),
        ]
        indexes = [models.Index(fields=("environment", "service", "split", "window_end"))]
