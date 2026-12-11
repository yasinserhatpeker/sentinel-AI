"""Audit trail: who changed what, when, in which project, under which request."""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditEntry(models.Model):
    """One state change. Project entries belong to a workspace; account events (sign-in,
    sign-out, failed sign-in) have none and are readable only by the superuser.

    Not a ``WorkspaceOwned`` model on purpose: reads always filter on an explicit workspace,
    so an account event can never fall into the demo scope by default.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("sentinel.Workspace", on_delete=models.CASCADE, null=True, blank=True, related_name="audit_entries")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # The actor's name at the time, kept when the user is later deleted; a principal for machines.
    actor_label = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=32, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)
    correlation_id = models.CharField(max_length=64, blank=True)
    summary = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-occurred_at", "-id")
        indexes = [
            models.Index(fields=("workspace", "occurred_at"), name="audit_workspace_time"),
            models.Index(fields=("action", "occurred_at"), name="audit_action_time"),
        ]
