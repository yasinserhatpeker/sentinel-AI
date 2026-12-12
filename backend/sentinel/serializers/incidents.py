from datetime import timedelta

from rest_framework import serializers

from .common import EnvironmentField


class IncidentQuerySerializer(serializers.Serializer):
    environment = EnvironmentField()
    service = serializers.RegexField(r"^(?:\*|[a-z][a-z0-9_.-]{0,95})$")
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    limit = serializers.IntegerField(min_value=1, max_value=100, required=False, default=50)
    owner = serializers.ChoiceField(choices=("any", "me", "none"), required=False, default="any")

    def validate(self, attrs):
        if attrs["end"] <= attrs["start"] or attrs["end"] - attrs["start"] > timedelta(days=30):
            raise serializers.ValidationError("incident_range_invalid")
        return attrs


ANALYSIS_LANGUAGES = ("tr", "en")


class IncidentActionSerializer(serializers.Serializer):
    environment = EnvironmentField()
    service = serializers.RegexField(r"^(?:\*|[a-z][a-z0-9_.-]{0,95})$")
    # The reader's language: which stored suggestion to show and which to ask for.
    language = serializers.ChoiceField(choices=ANALYSIS_LANGUAGES, default="tr")


class IncidentStatusSerializer(IncidentActionSerializer):
    status = serializers.ChoiceField(choices=("investigating", "resolved"))
