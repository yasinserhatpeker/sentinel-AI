"""Read-only evidence gate before replacing a live local detector."""

from django.utils import timezone

from sentinel.models import DetectorModel

from .comparison import compare_service_experiments


MINIMUM_SUPPORT = {
    "fit_sample_count": 100,
    "calibration_sample_count": 20,
    "validation_sample_count": 40,
    "complete_fit_sample_count": 90,
    "complete_calibration_sample_count": 20,
    "complete_validation_sample_count": 40,
    "fit_day_count": 2,
}


def promotion_review(model: DetectorModel) -> dict:
    """Require untouched normal and later fault support; never activate here."""
    reasons = []
    if model.environment != "local" or model.detector_type != "isolation_forest":
        reasons.append("candidate_scope_invalid")
    if model.status == DetectorModel.Status.ACTIVE:
        return {
            "schema_version": "model-promotion-review.v1", "model_id": str(model.pk),
            "eligible": True, "reasons": [], "already_active": True,
            "normal_support": model.configuration.get("training_diagnostics", {}),
            "fault_support": None,
        }
    if model.status != DetectorModel.Status.TRAINED:
        reasons.append("candidate_not_trained")
    diagnostics = model.configuration.get("training_diagnostics", {})
    if diagnostics.get("split_strategy") != "utc_day_purged_60m":
        reasons.append("independent_day_split_unavailable")
    for field, minimum in MINIMUM_SUPPORT.items():
        value = diagnostics.get(field)
        if not isinstance(value, int) or value < minimum:
            reasons.append(f"{field}_below_{minimum}")
    if reasons:
        return {
            "schema_version": "model-promotion-review.v1", "model_id": str(model.pk),
            "eligible": False, "reasons": reasons, "already_active": False,
            "normal_support": diagnostics, "fault_support": None,
        }
    try:
        comparison = compare_service_experiments(
            service=model.service, start=max(model.created_at, model.trained_until),
            end=timezone.now(), candidate=model, bound_labels=True,
        )
    except (FileNotFoundError, ValueError):
        reasons.append("candidate_artifact_unavailable")
        comparison = None
    if comparison is not None:
        support = comparison["experiment_support"]
        methods = comparison["methods"]
        controls = comparison["clean_controls"]
        candidate = methods["candidate_isolation_forest"]
        active = methods.get("active_isolation_forest")
        fault_kinds = {
            row["fault_type"] for row in comparison["experiments"]
            if row["common_fault_windows"] > 0
        }
        if support["experiments_with_common_fault_windows"] < 4:
            reasons.append("fresh_fault_experiments_below_4")
        if len(fault_kinds) < 3:
            reasons.append("fresh_fault_kinds_below_3")
        if controls["common_windows"] < 8:
            reasons.append("clean_comparison_windows_below_8")
        if active is None:
            reasons.append("active_model_comparison_unavailable")
        else:
            if candidate["missed_experiments"] > active["missed_experiments"]:
                reasons.append("missed_faults_worse_than_active")
            if candidate["false_positive"] > active["false_positive"]:
                reasons.append("false_alarms_worse_than_active")
            if controls["candidate_alerts"] > controls["active_alerts"]:
                reasons.append("clean_control_alerts_worse_than_active")
            if (candidate["missed_experiments"] >= active["missed_experiments"]
                    and candidate["false_positive"] >= active["false_positive"]
                    and controls["candidate_alerts"] >= controls["active_alerts"]):
                reasons.append("no_independent_improvement")
    return {
        "schema_version": "model-promotion-review.v1", "model_id": str(model.pk),
        "eligible": not reasons, "reasons": reasons, "already_active": False,
        "normal_support": diagnostics, "fault_support": comparison,
    }
