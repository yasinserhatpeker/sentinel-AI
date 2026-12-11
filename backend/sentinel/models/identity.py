"""Single sign-on: a project's OpenID Connect provider and the people linked to it.

Spec oidc-single-sign-on. Nothing from the provider is kept beyond the subject, the email and
the time of the last sign-in; ID and access tokens are never stored.
"""

import uuid

from django.conf import settings
from django.db import models

SSO_SESSION_HOURS = 8
GROUP_MAPPING_LIMIT = 50


class IdentityProvider(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.OneToOneField("sentinel.Workspace", on_delete=models.CASCADE, related_name="identity_provider")
    issuer = models.URLField(max_length=512)
    client_id = models.CharField(max_length=255)
    client_secret_encrypted = models.TextField()
    default_role = models.CharField(max_length=16, default="viewer")
    group_claim = models.CharField(max_length=64, default="groups")
    # [{"group": "...", "role": "..."}]; first match in role order owner > admin > operator > viewer wins.
    group_roles = models.JSONField(default=list)
    only_mapped_groups = models.BooleanField(default=False)
    require_sso = models.BooleanField(default=False)
    # The owner who turned on "require SSO" keeps password access (break-glass).
    break_glass_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class ExternalIdentity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.ForeignKey(IdentityProvider, on_delete=models.CASCADE, related_name="identities")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="external_identities")
    subject = models.CharField(max_length=255)
    email_at_sign_in = models.EmailField(max_length=254, blank=True, default="")
    last_sign_in_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "subject"], name="external_identity_subject_once"),
            models.UniqueConstraint(fields=["provider", "user"], name="external_identity_user_once"),
        ]
