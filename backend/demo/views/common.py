"""Permissions and response shapes shared by several view modules."""

from rest_framework import permissions

from ..detection.base import normalize_positive_score, normalize_signed_score
from ..models import DetectionDecision, DetectorModel, FaultExperiment


class IsSuperUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active and request.user.is_superuser)


def _decision_data(decision: DetectionDecision, *, detail: bool = False) -> dict:
    normalized_score = _normalized_decision_score(decision)
    data = {
        "id": str(decision.pk), "environment": decision.environment, "service": decision.service,
        "window_start": decision.feature.window_start, "detector_type": decision.detector_type,
        "detector_version": decision.detector_version, "configuration_version": decision.configuration_version,
        "model_version": decision.model_version or None, "score": normalized_score,
        "threshold": 0.5 if normalized_score is not None else None,
        "raw_score": decision.score, "raw_threshold": decision.threshold,
        "is_anomaly": decision.is_anomaly, "severity": decision.severity, "reasons": decision.reasons,
    }
    if detail:
        data["evidence"] = {
            "feature_id": decision.feature_id, "feature_schema_version": decision.feature.schema_version,
            "request_count": decision.feature.request_count, "error_rate": decision.feature.error_rate,
            "latency_p95_ms": decision.feature.latency_p95_ms, "cpu_average": decision.feature.cpu_average,
            "db_query_p95_ms": decision.feature.db_query_p95_ms, "queue_depth_max": decision.feature.queue_depth_max,
        }
    return data


def _normalized_decision_score(decision: DetectionDecision) -> float | None:
    if decision.normalized_score is not None:
        return decision.normalized_score
    if decision.detector_type == "isolation_forest":
        return normalize_signed_score(decision.score)
    return normalize_positive_score(decision.score, decision.threshold)


def _model_data(model: DetectorModel) -> dict:
    return {
        "id": str(model.pk), "model_version": model.model_version, "detector_type": model.detector_type,
        "detector_version": model.detector_version, "feature_schema_version": model.feature_schema_version,
        "environment": model.environment, "service": model.service, "status": model.status,
        "configuration": model.configuration, "feature_count": len(model.feature_names),
        "sample_count": model.sample_count, "trained_from": model.trained_from,
        "trained_until": model.trained_until, "created_at": model.created_at, "activated_at": model.activated_at,
        "artifact_available": bool(model.artifact_path),
    }


def _experiment_data(experiment: FaultExperiment) -> dict:
    return {
        "id": str(experiment.pk), "environment": experiment.environment, "service": experiment.service,
        "fault_type": experiment.fault_type, "status": experiment.status, "parameters": experiment.parameters,
        "duration_seconds": experiment.duration_seconds, "seed": experiment.seed,
        "created_by": experiment.created_by_id, "repeated_from": str(experiment.repeated_from_id) if experiment.repeated_from_id else None,
        "created_at": experiment.created_at, "started_at": experiment.started_at, "expires_at": experiment.expires_at,
        "stopped_at": experiment.stopped_at, "recovery_until": experiment.recovery_until,
        "failure_reason": experiment.failure_reason or None,
    }
