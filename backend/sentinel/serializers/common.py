from datetime import timedelta

from rest_framework import serializers


# Workspace environments such as production or staging; the demo stack uses local only.
ENVIRONMENT_PATTERN = r"^[a-z][a-z0-9-]{0,31}$"


class EnvironmentField(serializers.RegexField):
    """``local`` in the demo workspace, any well-formed name in a customer workspace."""

    def __init__(self, **kwargs):
        super().__init__(ENVIRONMENT_PATTERN, **kwargs)

    def to_internal_value(self, data):
        from ..workspaces.scope import DEMO_WORKSPACE_SLUG, active_workspace

        value = super().to_internal_value(data)
        workspace = active_workspace()
        if (workspace is None or workspace.slug == DEMO_WORKSPACE_SLUG) and value != "local":
            self.fail("invalid_choice", input=value)
        return value

    default_error_messages = {"invalid_choice": '"{input}" is not a valid choice.'}


class BoundedAnalysisQuerySerializer(serializers.Serializer):
    environment = EnvironmentField()
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$")
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    limit = serializers.IntegerField(min_value=1, max_value=500, required=False, default=200)
    all_time = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs["end"] <= attrs["start"]:
            raise serializers.ValidationError("analysis_range_invalid")
        if attrs["end"] - attrs["start"] > timedelta(days=30):
            raise serializers.ValidationError("analysis_range_exceeds_maximum")
        return attrs


class LocalEnvironmentSerializer(serializers.Serializer):
    environment = serializers.ChoiceField(choices=("local",))
