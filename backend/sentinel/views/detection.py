"""Detector decisions, model lifecycle and evaluations."""

from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from ..workspaces.resolution import WorkspaceScopedView

from .. import audit
from ..auth.permissions import IsDashboardUser
from ..common.exceptions import AnalysisReadinessConflict
from ..detection.isolation_forest import activate_model, train_isolation_forest
from ..detection.promotion import promotion_review
from ..detection.readiness import model_data_readiness
from ..detection.sequences import materialize_sequence_journals, train_lstm_prototype
from ..models import DetectionDecision, DetectorEvaluation, DetectorModel, TelemetryFeature
from ..serializers.common import BoundedAnalysisQuerySerializer, LocalEnvironmentSerializer
from ..serializers.detection import LstmPrototypeTrainSerializer, ModelTrainSerializer
from .common import IsSuperUser, _decision_data, _model_data


class AnomalyListView(WorkspaceScopedView):
    permission_classes = [IsDashboardUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        queryset = DetectionDecision.objects.filter(
            environment=scope["environment"], service=scope["service"], is_anomaly=True,
            feature__window_start__gte=scope["start"], feature__window_start__lt=scope["end"],
        ).select_related("feature").order_by("-feature__window_start", "detector_type")[:scope["limit"]]
        return Response({"schema_version": "anomalies.v1", "scope": {key: scope[key] for key in ("environment", "service", "start", "end")}, "results": [_decision_data(item) for item in queryset]})


class AnomalyDetailView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def get(self, request, anomaly_id):
        serializer = LocalEnvironmentSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        try:
            decision = DetectionDecision.objects.select_related("feature").get(pk=anomaly_id, environment=serializer.validated_data["environment"], is_anomaly=True)
        except DetectionDecision.DoesNotExist as error:
            raise NotFound("anomaly_not_found") from error
        return Response({"schema_version": "anomalies.v1", "anomaly": _decision_data(decision, detail=True)})


class ModelListView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        models = DetectorModel.objects.filter(environment=scope["environment"], service=scope["service"])
        if not scope["all_time"]:
            models = models.filter(created_at__gte=scope["start"], created_at__lt=scope["end"])
        models = models.order_by("-created_at")[:scope["limit"]]
        return Response({"schema_version": "models.v1", "results": [_model_data(model) for model in models]})


class ModelReadinessView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        start = scope["start"]
        end = scope["end"]
        if scope["all_time"]:
            first_feature = TelemetryFeature.objects.filter(
                schema_version="features.v2",
                environment=scope["environment"],
                service=scope["service"],
            ).order_by("window_start").first()
            if first_feature is not None:
                start = first_feature.window_start
                end = timezone.now()
        return Response(model_data_readiness(
            environment=scope["environment"],
            service=scope["service"],
            start=start,
            end=end,
        ))


class ModelTrainView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def post(self, request):
        serializer = ModelTrainSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            model = train_isolation_forest(environment=data["environment"], service=data["service"], start=data["start"], end=data["end"], minimum_samples=data["minimum_samples"], contamination=data["contamination"], random_state=data["random_state"])
        except ValueError as error:
            if str(error) == "model_training_insufficient_samples":
                raise AnalysisReadinessConflict(str(error)) from error
            raise ValidationError(str(error)) from error
        audit.record("model.trained", actor=request.user, workspace=request.workspace, target=model,
                     summary={"service": model.service, "model_version": model.model_version})
        return Response({"schema_version": "models.v1", "model": _model_data(model)}, status=status.HTTP_201_CREATED)


class ModelActivateView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def post(self, request, model_id):
        serializer = LocalEnvironmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            model = DetectorModel.objects.get(pk=model_id, environment=serializer.validated_data["environment"])
        except DetectorModel.DoesNotExist as error:
            raise NotFound("model_not_found") from error
        review = promotion_review(model)
        if not review["eligible"]:
            raise AnalysisReadinessConflict("model_promotion_evidence_insufficient")
        if review["already_active"]:
            return Response({"schema_version": "models.v1", "model": _model_data(model)})
        try:
            model = activate_model(model)
        except ValueError as error:
            raise ValidationError(str(error)) from error
        audit.record("model.activated", actor=request.user, workspace=request.workspace, target=model,
                     summary={"service": model.service, "model_version": model.model_version})
        return Response({"schema_version": "models.v1", "model": _model_data(model)})


class ModelPromotionReviewView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def get(self, request, model_id):
        serializer = LocalEnvironmentSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        try:
            model = DetectorModel.objects.get(pk=model_id, environment=serializer.validated_data["environment"])
        except DetectorModel.DoesNotExist as error:
            raise NotFound("model_not_found") from error
        return Response(promotion_review(model))


class LstmPrototypeTrainView(WorkspaceScopedView):
    """Run the gated offline prototype explicitly; it never activates a live model."""

    permission_classes = [IsSuperUser]

    def post(self, request):
        serializer = LstmPrototypeTrainSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            materialized = materialize_sequence_journals(
                environment=data["environment"], service=data["service"],
                sequence_length=data["sequence_length"], start=data["start"], end=data["end"],
            )
            result = train_lstm_prototype(
                environment=data["environment"], service=data["service"],
                minimum_sequences=data["minimum_sequences"], epochs=data["epochs"], seed=data["seed"],
                start=data["start"], end=data["end"],
            )
        except ValueError as error:
            if str(error) in {"lstm_minimum_sequences_not_met", "lstm_split_incomplete"}:
                raise AnalysisReadinessConflict(str(error)) from error
            raise ValidationError(str(error)) from error
        return Response({
            "schema_version": "lstm-prototype-result.v1",
            "environment": data["environment"], "service": data["service"],
            "materialized_sequence_count": materialized,
            "sequence_length": data["sequence_length"], "epochs": data["epochs"], "seed": data["seed"],
            "train_samples": result.train_samples, "validation_samples": result.validation_samples,
            "test_samples": result.test_samples, "validation_accuracy": result.validation_accuracy,
            "test_accuracy": result.test_accuracy, "activated": False,
        })


class EvaluationListView(WorkspaceScopedView):
    permission_classes = [IsSuperUser]

    def get(self, request):
        serializer = BoundedAnalysisQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data
        evaluations = DetectorEvaluation.objects.filter(experiment__environment=scope["environment"], experiment__service=scope["service"])
        if not scope["all_time"]:
            evaluations = evaluations.filter(evaluated_at__gte=scope["start"], evaluated_at__lt=scope["end"])
        evaluations = evaluations.select_related("experiment").order_by("-evaluated_at")[:scope["limit"]]
        results = [{"id": str(item.pk), "experiment_id": str(item.experiment_id), "detector_type": item.detector_type, "detector_version": item.detector_version, "configuration_version": item.configuration_version, "model_version": item.model_version or None, "confusion": {"true_positive": item.true_positive, "false_positive": item.false_positive, "true_negative": item.true_negative, "false_negative": item.false_negative}, "precision": item.precision, "recall": item.recall, "f1_score": item.f1_score, "false_positive_rate": item.false_positive_rate, "detection_delay_seconds": item.detection_delay_seconds, "recovery_delay_seconds": item.recovery_delay_seconds, "evaluated_at": item.evaluated_at} for item in evaluations]
        return Response({"schema_version": "evaluations.v1", "results": results})
