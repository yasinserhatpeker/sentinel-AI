from rest_framework import serializers

from ..models import FaultExperiment


class FaultExperimentCreateSerializer(serializers.Serializer):
    environment = serializers.ChoiceField(choices=("local",))
    # Checked against the demo system's declared fault targets when the experiment starts.
    service = serializers.RegexField(r"^[a-z][a-z0-9_.-]{0,95}$")
    fault_type = serializers.ChoiceField(choices=FaultExperiment.FaultType.choices)
    duration_seconds = serializers.IntegerField(min_value=15, max_value=600)
    parameters = serializers.DictField(child=serializers.FloatField())
    seed = serializers.IntegerField(min_value=0, max_value=2147483647, required=False, default=42)

    def validate_parameters(self, value):
        if len(value) != 1:
            raise serializers.ValidationError("fault_parameters_invalid")
        return value
