"""Workspaces (tenants), memberships, ingestion keys and the per-workspace service registry."""

import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

# Plans differ only by the projects an account may own; services are never limited.
# Enterprise is priced by the team per project count and has no fixed limit.
PLAN_PROJECT_LIMIT = {"free": 1, "premium": 5, "enterprise": None}
PLAN_RANK = {"free": 0, "premium": 1, "enterprise": 2}
INGESTION_KEY_PREFIX = "snt"
INVITATION_TOKEN_PREFIX = "sntinv"
INVITATION_LIFETIME_DAYS = 7
AUDIT_RETENTION_RANGE = (90, 2555)


class Workspace(models.Model):
    class Plan(models.TextChoices):
        FREE = "free", "Free"
        PREMIUM = "premium", "Premium"
        ENTERPRISE = "enterprise", "Enterprise"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=96)
    slug = models.SlugField(max_length=48, unique=True)
    plan = models.CharField(max_length=16, choices=Plan.choices, default=Plan.FREE)
    # Days audit entries are kept; the owner sets it within AUDIT_RETENTION_RANGE.
    audit_retention_days = models.PositiveIntegerField(default=365)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "slug")

    def __str__(self) -> str:
        return self.slug


class WorkspaceMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Admin"
        OPERATOR = "operator", "Operator"
        VIEWER = "viewer", "Viewer"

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


SERVICE_MAP_LIMITS = {"services": 200, "edges": 1000}


class ServiceMapEntry(models.Model):
    """One service of a project's declared map: what it is and which services it calls.

    The map is project data, loaded by the owner (API or ``load_service_map``). Model features
    read their dependency context from it, so the product never names a monitored system.
    """

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="service_map")
    service = models.CharField(max_length=96)
    description = models.CharField(max_length=160, blank=True, default="")
    depends_on = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("service",)
        constraints = [
            models.UniqueConstraint(fields=("workspace", "service"), name="unique_service_map_entry"),
        ]


def hash_invitation_token(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


class WorkspaceInvitation(models.Model):
    """A one-time link that adds a member with a fixed role. Only a SHA-256 hash is stored."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="invitations")
    role = models.CharField(max_length=16, choices=WorkspaceMembership.Role.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    accepted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)

    @classmethod
    def issue(cls, workspace: Workspace, *, role: str, created_by=None) -> tuple["WorkspaceInvitation", str]:
        """Create an invitation and return it with the token, which is never stored or shown again."""

        secret = secrets.token_urlsafe(32)
        invitation = cls.objects.create(
            workspace=workspace, role=role, token_hash=hash_invitation_token(secret), created_by=created_by,
            expires_at=timezone.now() + timedelta(days=INVITATION_LIFETIME_DAYS),
        )
        return invitation, f"{INVITATION_TOKEN_PREFIX}_{secret}"

    @property
    def state(self) -> str:
        if self.accepted_at is not None:
            return "accepted"
        if self.revoked_at is not None:
            return "revoked"
        if self.expires_at <= timezone.now():
            return "expired"
        return "open"
