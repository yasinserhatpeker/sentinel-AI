"""Incident notifications: Slack and Teams channels, their deliveries, and each user's inbox.

Spec incident-notifications. Rows hold IDs, the event and the severity only; message text is
built from the incident when it is sent or shown, never stored.
"""

import uuid

from django.conf import settings
from django.db import models

NOTIFICATION_EVENTS = ("incident.opened", "incident.severity_raised", "incident.resolved")
NOTIFICATION_SEVERITIES = ("warning", "critical")
CHANNEL_LIMIT = 20
NOTIFICATION_RETENTION_DAYS = 90


class NotificationChannel(models.Model):
    """A Slack or Teams incoming webhook of one workspace. The URL is stored encrypted."""

    class Kind(models.TextChoices):
        SLACK = "slack", "Slack"
        TEAMS = "teams", "Microsoft Teams"

    class Language(models.TextChoices):
        TR = "tr", "Türkçe"
        EN = "en", "English"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("sentinel.Workspace", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    name = models.CharField(max_length=64)
    url_encrypted = models.TextField()
    url_hint = models.CharField(max_length=96)
    events = models.JSONField(default=list)
    min_severity = models.CharField(max_length=16, default="warning")
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.TR)
    enabled = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at",)
        indexes = [models.Index(fields=["workspace", "enabled"])]


class NotificationDelivery(models.Model):
    """One message to one channel for one incident event; the unique key makes it at most once."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("sentinel.Workspace", on_delete=models.CASCADE, related_name="+")
    channel = models.ForeignKey(NotificationChannel, on_delete=models.CASCADE, related_name="deliveries")
    incident_id = models.UUIDField()
    event = models.CharField(max_length=32)
    severity = models.CharField(max_length=16)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    error_code = models.CharField(max_length=32, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["channel", "incident_id", "event", "severity"], name="notification_delivery_once"),
        ]
        indexes = [models.Index(fields=["channel", "-created_at"]), models.Index(fields=["created_at"])]


class UserNotification(models.Model):
    """An inbox entry: one user, one incident event, in one workspace."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("sentinel.Workspace", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    incident_id = models.UUIDField()
    event = models.CharField(max_length=32)
    severity = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "incident_id", "event", "severity"], name="user_notification_once"),
        ]
        indexes = [models.Index(fields=["user", "workspace", "-created_at"]), models.Index(fields=["created_at"])]


class NotificationPreference(models.Model):
    """What one user wants in their inbox for one workspace. Absent means the defaults."""

    workspace = models.ForeignKey("sentinel.Workspace", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    in_app_enabled = models.BooleanField(default=True)
    events = models.JSONField(default=list)
    min_severity = models.CharField(max_length=16, default="warning")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "user"], name="notification_preference_once")]
