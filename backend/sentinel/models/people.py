"""Per-person dashboard data: saved incident views and the profile (spec dashboard-saved-views-and-ownership)."""

import uuid

from django.conf import settings
from django.db import models

SAVED_VIEW_LIMIT = 20
SAVED_VIEW_NAME_MAX = 48


class SavedView(models.Model):
    """One person's named Olaylar filter in one workspace. Personal only: never shown to others."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("sentinel.Workspace", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=SAVED_VIEW_NAME_MAX)
    filter = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "user", "name"], name="saved_view_name_once")]
        indexes = [models.Index(fields=("workspace", "user", "created_at"))]


class UserProfile(models.Model):
    """Language and theme for one person, the same in every workspace. The name stays on the user."""

    class Language(models.TextChoices):
        TR = "tr", "Türkçe"
        EN = "en", "English"

    class Theme(models.TextChoices):
        LIGHT = "light", "Light"
        DARK = "dark", "Dark"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sentinel_profile")
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.TR)
    theme = models.CharField(max_length=8, choices=Theme.choices, default=Theme.LIGHT)
    updated_at = models.DateTimeField(auto_now=True)
