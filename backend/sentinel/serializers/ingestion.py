import re
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from .common import EnvironmentField


class MetricSerializer(serializers.Serializer):
    name = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,127}$")
    value = serializers.FloatField()
    unit = serializers.RegexField(r"^[a-zA-Z0-9_./-]{1,32}$", required=False, allow_blank=False)


class TelemetryContextSerializer(serializers.Serializer):
    environment = EnvironmentField()
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$")
    instance = serializers.RegexField(r"^[a-zA-Z0-9_.-]{1,96}$")
    deployment_id = serializers.RegexField(
        r"^[a-zA-Z0-9_.-]{1,96}$", required=False, allow_blank=False
    )
    trace_id = serializers.RegexField(r"^[a-fA-F0-9]{16,32}$", required=False, allow_blank=False)


# The only labels a measurement may carry, each with the only shape it may have. Free keys or
# values could smuggle user IDs, emails or paths into stored telemetry (spec
# demo-services-decoupling, customer data boundary); anything else fails the batch.
DIMENSION_RULES = {
    "route": re.compile(r"^[a-zA-Z0-9_.-]{1,64}$"),
    "method": re.compile(r"^(GET|HEAD|POST|PUT|PATCH|DELETE|OPTIONS|TRACE|CONNECT|_OTHER)$"),
    "status_class": re.compile(r"^[1-5]xx$"),
    "queue": re.compile(r"^[a-z][a-z0-9_.-]{0,63}$"),
    "outcome": re.compile(r"^(queued|completed|failed|retried)$"),
    "correlation_id": re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
}


class TelemetryEventSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    observed_at = serializers.DateTimeField()
    metric = MetricSerializer()
    context = TelemetryContextSerializer()
    dimensions = serializers.DictField(child=serializers.CharField(max_length=64), required=False, default=dict)

    def validate_observed_at(self, value):
        now = timezone.now()
        if value < now - timedelta(days=7) or value > now + timedelta(minutes=5):
            raise serializers.ValidationError("telemetry_timestamp_out_of_range")
        return value

    def validate_dimensions(self, value):
        if any(key not in DIMENSION_RULES for key in value):
            raise serializers.ValidationError("telemetry_dimension_key_invalid")
        if any(not DIMENSION_RULES[key].fullmatch(item) for key, item in value.items()):
            raise serializers.ValidationError("telemetry_dimension_value_invalid")
        return value


class TelemetryBatchSerializer(serializers.Serializer):
    schema_version = serializers.ChoiceField(choices=("telemetry.v1",))
    events = TelemetryEventSerializer(many=True, min_length=1, max_length=100)

    def validate_events(self, value):
        event_ids = [event["event_id"] for event in value]
        if len(event_ids) != len(set(event_ids)):
            raise serializers.ValidationError("telemetry_event_id_duplicate_in_batch")
        return value


class TechnicalEvidenceEventSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    observed_at = serializers.DateTimeField()
    kind = serializers.ChoiceField(choices=("log", "span"))
    environment = EnvironmentField()
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$")
    deployment_id = serializers.RegexField(r"^[a-zA-Z0-9_.-]{1,96}$", required=False, default="")
    trace_id = serializers.RegexField(r"^[a-fA-F0-9]{16,32}$", required=False, default="")
    correlation_id = serializers.UUIDField(required=False, allow_null=True)
    event_code = serializers.ChoiceField(choices=("request.completed", "request.failed", "http.server"))
    severity = serializers.ChoiceField(choices=("info", "error"), required=False, default="info")
    duration_ms = serializers.FloatField(min_value=0, max_value=600000, required=False, allow_null=True)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - set(self.fields):
            raise serializers.ValidationError("evidence_fields_invalid")
        return super().to_internal_value(data)

    def validate_observed_at(self, value):
        now = timezone.now()
        if value < now - timedelta(days=7) or value > now + timedelta(minutes=5):
            raise serializers.ValidationError("evidence_timestamp_out_of_range")
        return value

    def validate(self, attrs):
        if attrs["kind"] == "span" and (not attrs.get("trace_id") or attrs.get("duration_ms") is None or attrs["event_code"] != "http.server"):
            raise serializers.ValidationError("span_fields_invalid")
        if attrs["kind"] == "log" and (attrs["event_code"] == "http.server" or attrs.get("duration_ms") is not None):
            raise serializers.ValidationError("log_fields_invalid")
        return attrs


class TechnicalEvidenceBatchSerializer(serializers.Serializer):
    schema_version = serializers.ChoiceField(choices=("technical-evidence.v1",))
    events = TechnicalEvidenceEventSerializer(many=True, min_length=1, max_length=50)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - set(self.fields):
            raise serializers.ValidationError("evidence_batch_fields_invalid")
        return super().to_internal_value(data)

    def validate_events(self, value):
        if len({event["event_id"] for event in value}) != len(value):
            raise serializers.ValidationError("evidence_id_duplicate_in_batch")
        return value


CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


class DeploymentEventSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    deployed_at = serializers.DateTimeField()
    environment = EnvironmentField()
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$")
    deployment_id = serializers.RegexField(r"^[a-zA-Z0-9_.+-]{1,96}$")
    commit = serializers.RegexField(r"^[a-fA-F0-9]{7,40}$", required=False, default="")
    description = serializers.CharField(max_length=160, required=False, default="", allow_blank=True, trim_whitespace=True)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - set(self.fields):
            raise serializers.ValidationError("deployment_fields_invalid")
        return super().to_internal_value(data)

    def validate_deployed_at(self, value):
        now = timezone.now()
        if value < now - timedelta(days=settings.RAW_TELEMETRY_RETENTION_DAYS) or value > now + timedelta(minutes=5):
            raise serializers.ValidationError("deployment_timestamp_out_of_range")
        return value

    def validate_commit(self, value):
        return value.lower()

    def validate_description(self, value):
        return CONTROL_CHARACTERS.sub(" ", value).strip()


class DeploymentBatchSerializer(serializers.Serializer):
    schema_version = serializers.ChoiceField(choices=("deployment.v1",))
    events = DeploymentEventSerializer(many=True, min_length=1, max_length=10)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - set(self.fields):
            # A top-level serializer needs a mapping here, not a bare message.
            raise serializers.ValidationError({"non_field_errors": ["deployment_batch_fields_invalid"]})
        return super().to_internal_value(data)

    def validate_events(self, value):
        if len({event["event_id"] for event in value}) != len(value):
            raise serializers.ValidationError("deployment_id_duplicate_in_batch")
        return value
