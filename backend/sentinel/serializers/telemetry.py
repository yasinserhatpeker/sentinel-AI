from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .common import EnvironmentField


class TraceQuerySerializer(serializers.Serializer):
    environment = EnvironmentField()
    service = serializers.RegexField(r"^(?:\*|[a-z][a-z0-9_.-]{0,95})$")
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["end"] <= attrs["start"] or attrs["end"] - attrs["start"] > timedelta(days=1):
            raise serializers.ValidationError("trace_range_invalid")
        return attrs


class TelemetryServiceQuerySerializer(serializers.Serializer):
    environment = EnvironmentField()


class TelemetryQualityQuerySerializer(TelemetryServiceQuerySerializer):
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$")
    range = serializers.ChoiceField(choices=("1h", "6h", "24h", "all"), default="24h")


class TelemetryAggregateQuerySerializer(serializers.Serializer):
    environment = EnvironmentField()
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$")
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()

    def validate(self, attrs):
        start = attrs["start"]
        end = attrs["end"]
        if timezone.is_naive(start) or timezone.is_naive(end):
            raise serializers.ValidationError("telemetry_range_must_be_utc_aware")
        if end <= start:
            raise serializers.ValidationError("telemetry_range_invalid")
        if end - start > timedelta(hours=24):
            raise serializers.ValidationError("telemetry_range_exceeds_maximum")
        return attrs


SERIES_BUCKETS = {"1m": 1, "5m": 5, "15m": 15}


SERIES_MAX_POINTS = 500


class TelemetrySeriesQuerySerializer(serializers.Serializer):
    """Bounded, time-bucketed series; instances and dimensions are folded server-side."""

    environment = EnvironmentField()
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$", required=False)
    metric = serializers.RegexField(r"^[a-z][a-z0-9_.]{0,127}$", required=False, default="http.server.request_count")
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    bucket = serializers.ChoiceField(choices=tuple(SERIES_BUCKETS), default="1m")

    def validate(self, attrs):
        start = attrs["start"]
        end = attrs["end"]
        if timezone.is_naive(start) or timezone.is_naive(end):
            raise serializers.ValidationError("telemetry_range_must_be_utc_aware")
        if end <= start:
            raise serializers.ValidationError("telemetry_range_invalid")
        if end - start > timedelta(hours=24):
            raise serializers.ValidationError("telemetry_range_exceeds_maximum")
        if (end - start) / timedelta(minutes=SERIES_BUCKETS[attrs["bucket"]]) > SERIES_MAX_POINTS:
            raise serializers.ValidationError("telemetry_series_too_many_buckets")
        return attrs
