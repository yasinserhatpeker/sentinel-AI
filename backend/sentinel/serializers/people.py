"""Saved incident views, incident owner and profile payloads (spec dashboard-saved-views-and-ownership)."""

from rest_framework import serializers

from ..models import SAVED_VIEW_NAME_MAX, UserProfile
from .incidents import IncidentActionSerializer

SAVED_VIEW_FILTER_VERSION = 1
SERVICE_PATTERN = r"^(?:\*|[a-z][a-z0-9_.-]{0,95})$"


class SavedViewFilterSerializer(serializers.Serializer):
    """The Olaylar filter a view stores. Unknown keys are refused, so the stored shape stays known."""

    v = serializers.ChoiceField(choices=(SAVED_VIEW_FILTER_VERSION,))
    service = serializers.RegexField(SERVICE_PATTERN, default="*")
    severity = serializers.ChoiceField(choices=("all", "warning", "critical"), default="all")
    tab = serializers.ChoiceField(choices=("all", "open", "investigating", "resolved"), default="open")
    owner = serializers.ChoiceField(choices=("any", "me", "none"), default="any")

    def to_internal_value(self, data):
        if isinstance(data, dict) and set(data) - set(self.fields):
            raise serializers.ValidationError("saved_view_filter_key_unknown")
        return super().to_internal_value(data)


class SavedViewSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=SAVED_VIEW_NAME_MAX, trim_whitespace=True)
    filter = SavedViewFilterSerializer()

    def validate(self, attrs):
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError("saved_view_key_unknown")
        return attrs


class IncidentOwnerSerializer(IncidentActionSerializer):
    # "me", a user id, or null to clear.
    owner = serializers.JSONField(allow_null=True)

    def validate_owner(self, value):
        if value is None or value == "me":
            return value
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            return value
        raise serializers.ValidationError("incident_owner_invalid")


class ProfileSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False, allow_blank=False, trim_whitespace=True)
    language = serializers.ChoiceField(choices=UserProfile.Language.values, required=False)
    theme = serializers.ChoiceField(choices=UserProfile.Theme.values, required=False)

    def validate(self, attrs):
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError("profile_key_unknown")
        if not attrs:
            raise serializers.ValidationError("profile_empty")
        return attrs
