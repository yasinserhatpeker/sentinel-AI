import re
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from .models import FaultExperiment, Order

# Workspace environments such as production or staging; the demo stack uses local only.
ENVIRONMENT_PATTERN = r"^[a-z][a-z0-9-]{0,31}$"


class EnvironmentField(serializers.RegexField):
    """``local`` in the demo workspace, any well-formed name in a customer workspace."""

    def __init__(self, **kwargs):
        super().__init__(ENVIRONMENT_PATTERN, **kwargs)

    def to_internal_value(self, data):
        from .workspaces.scope import DEMO_WORKSPACE_SLUG, active_workspace

        value = super().to_internal_value(data)
        workspace = active_workspace()
        if (workspace is None or workspace.slug == DEMO_WORKSPACE_SLUG) and value != "local":
            self.fail("invalid_choice", input=value)
        return value

    default_error_messages = {"invalid_choice": '"{input}" is not a valid choice.'}


class OrderCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ("reference", "amount")


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ("id", "reference", "amount", "status", "created_at")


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


class TelemetryEventSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    observed_at = serializers.DateTimeField()
    metric = MetricSerializer()
    context = TelemetryContextSerializer()
    dimensions = serializers.DictField(
        child=serializers.RegexField(r"^[a-zA-Z0-9_.-]{1,64}$"), required=False, default=dict
    )

    def validate_observed_at(self, value):
        now = timezone.now()
        if value < now - timedelta(days=7) or value > now + timedelta(minutes=5):
            raise serializers.ValidationError("telemetry_timestamp_out_of_range")
        return value

    def validate_dimensions(self, value):
        if len(value) > 10:
            raise serializers.ValidationError("telemetry_dimensions_limit_exceeded")
        if any(not key.replace("_", "").replace(".", "").replace("-", "").isalnum() for key in value):
            raise serializers.ValidationError("telemetry_dimension_key_invalid")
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


class IncidentQuerySerializer(serializers.Serializer):
    environment = EnvironmentField()
    service = serializers.RegexField(r"^(?:\*|[a-z][a-z0-9_.-]{0,95})$")
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    limit = serializers.IntegerField(min_value=1, max_value=100, required=False, default=50)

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


class ModelTrainSerializer(BoundedAnalysisQuerySerializer):
    minimum_samples = serializers.IntegerField(min_value=50, max_value=100000, required=False, default=50)
    contamination = serializers.FloatField(min_value=0.001, max_value=0.5, required=False, default=0.05)
    random_state = serializers.IntegerField(min_value=0, max_value=2147483647, required=False, default=42)


class LstmPrototypeTrainSerializer(BoundedAnalysisQuerySerializer):
    minimum_sequences = serializers.IntegerField(min_value=60, max_value=100000, required=False, default=60)
    sequence_length = serializers.IntegerField(min_value=12, max_value=288, required=False, default=12)
    epochs = serializers.IntegerField(min_value=1, max_value=200, required=False, default=25)
    seed = serializers.IntegerField(min_value=0, max_value=2147483647, required=False, default=42)


class FaultExperimentCreateSerializer(serializers.Serializer):
    environment = serializers.ChoiceField(choices=("local",))
    service = serializers.ChoiceField(choices=("orders-api", "payments-api", "inventory-api", "notifications-api", "reporting-worker"))
    fault_type = serializers.ChoiceField(choices=FaultExperiment.FaultType.choices)
    duration_seconds = serializers.IntegerField(min_value=15, max_value=600)
    parameters = serializers.DictField(child=serializers.FloatField())
    seed = serializers.IntegerField(min_value=0, max_value=2147483647, required=False, default=42)

    def validate_parameters(self, value):
        if len(value) != 1:
            raise serializers.ValidationError("fault_parameters_invalid")
        return value

