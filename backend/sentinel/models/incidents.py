"""Incidents built from correlated decisions and their advisory analyses."""

import uuid

from django.conf import settings
from django.db import models

from ..workspaces.scope import WorkspaceOwned

from .detection import DetectionDecision


class Incident(WorkspaceOwned):
    """Human-reviewed case grouping related detector decisions."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        INVESTIGATING = "investigating", "Investigating"
        RESOLVED = "resolved", "Resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    environment = models.CharField(max_length=32)
    root_service = models.CharField(max_length=96)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    severity = models.CharField(max_length=16, choices=DetectionDecision.Severity.choices)
    started_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    resolved_at = models.DateTimeField(null=True, blank=True)
    correlation_version = models.CharField(max_length=32, default="incident-correlation.v1")
    # The person handling it; cleared when they leave the workspace.
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=("environment", "status", "last_seen_at"))]


class IncidentMembership(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="memberships")
    decision = models.OneToOneField(DetectionDecision, on_delete=models.PROTECT, related_name="incident_membership")
    correlation_reason = models.CharField(max_length=64)
    joined_at = models.DateTimeField(auto_now_add=True)


class IncidentTimelineEvent(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="timeline")
    event_type = models.CharField(max_length=24)
    occurred_at = models.DateTimeField()
    actor = models.CharField(max_length=96, default="system")
    decision = models.ForeignKey(DetectionDecision, on_delete=models.PROTECT, null=True, blank=True)
    details = models.JSONField(default=dict)

    class Meta:
        ordering = ("occurred_at", "id")


class IncidentAnalysis(models.Model):
    """Versioned advisory result; provider failures never modify incident status."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETE = "complete", "Complete"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="analyses")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    context_version = models.CharField(max_length=32, default="root-cause-context.v1")
    provider_model = models.CharField(max_length=96, blank=True)
    context = models.JSONField(default=dict)
    result = models.JSONField(default=dict)
    failure_code = models.CharField(max_length=48, blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
