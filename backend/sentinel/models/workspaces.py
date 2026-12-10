"""Workspaces (tenants), memberships, ingestion keys and the per-workspace service registry."""

import hashlib
import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

# Plans differ only by the projects an account may own; services are never limited.
# Enterprise is priced by the team per project count and has no fixed limit.
PLAN_PROJECT_LIMIT = {"free": 1, "premium": 5, "enterprise": None}
PLAN_RANK = {"free": 0, "premium": 1, "enterprise": 2}
INGESTION_KEY_PREFIX = "snt"


class Workspace(models.Model):
    class Plan(models.TextChoices):
        FREE = "free", "Free"
        PREMIUM = "premium", "Premium"
        ENTERPRISE = "enterprise", "Enterprise"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=96)
    slug = models.SlugField(max_length=48, unique=True)
    plan = models.CharField(max_length=16, choices=Plan.choices, default=Plan.FREE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "slug")

    def __str__(self) -> str:
        return self.slug


class WorkspaceMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        OPERATOR = "operator", "Operator"

    # A user may belong to several workspaces (projects), once each.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workspace_memberships")
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.OPERATOR)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.UniqueConstraint(fields=("user", "workspace"), name="unique_workspace_membership"),
        ]


def hash_ingestion_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


class IngestionKey(models.Model):
    """A workspace's telemetry key. Only a prefix and a SHA-256 hash are stored."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="ingestion_keys")
    prefix = models.CharField(max_length=16, unique=True)
    secret_hash = models.CharField(max_length=64)
    label = models.CharField(max_length=64, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)

    @classmethod
    def issue(cls, workspace: Workspace, *, label: str = "", created_by=None) -> tuple["IngestionKey", str]:
        """Create a key and return it with the full token, which is never stored or shown again."""

        prefix = secrets.token_hex(4)
        secret = secrets.token_urlsafe(32)
        key = cls.objects.create(
            workspace=workspace, prefix=prefix, secret_hash=hash_ingestion_secret(secret),
            label=label[:64], created_by=created_by,
        )
        return key, f"{INGESTION_KEY_PREFIX}_{prefix}_{secret}"

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None

    def revoke(self) -> None:
        if self.revoked_at is None:
            self.revoked_at = timezone.now()
            self.save(update_fields=("revoked_at",))


class WorkspaceService(models.Model):
    """Every (environment, service) pair a workspace has sent, for the project's service list. Plans do not limit them."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="services")
    environment = models.CharField(max_length=32)
    service = models.CharField(max_length=96)
    first_seen_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("environment", "service")
        constraints = [
            models.UniqueConstraint(fields=("workspace", "environment", "service"), name="unique_workspace_service"),
        ]
