from rest_framework import serializers

from .common import BoundedAnalysisQuerySerializer


class ModelTrainSerializer(BoundedAnalysisQuerySerializer):
    minimum_samples = serializers.IntegerField(min_value=50, max_value=100000, required=False, default=50)
    contamination = serializers.FloatField(min_value=0.001, max_value=0.5, required=False, default=0.05)
    random_state = serializers.IntegerField(min_value=0, max_value=2147483647, required=False, default=42)


class LstmPrototypeTrainSerializer(BoundedAnalysisQuerySerializer):
    minimum_sequences = serializers.IntegerField(min_value=60, max_value=100000, required=False, default=60)
    sequence_length = serializers.IntegerField(min_value=12, max_value=288, required=False, default=12)
    epochs = serializers.IntegerField(min_value=1, max_value=200, required=False, default=25)
    seed = serializers.IntegerField(min_value=0, max_value=2147483647, required=False, default=42)
