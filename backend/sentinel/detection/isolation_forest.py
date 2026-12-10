"""Versioned Isolation Forest training, activation and local artifact scoring."""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from sentinel.models import DetectionDecision, DetectorModel, TelemetryFeature
from sentinel.telemetry_pipeline import BASE_FEATURE_FIELDS, EXTRA_FEATURE_FIELDS, FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3

from .base import DetectionResult, DetectorMetadata, normalize_signed_score
from .service import persist_detection
from .training_data import normal_training_features


ISOLATION_FOREST_VERSION = "1.6.0"
ROLLING_HISTORY_EMBARGO = timedelta(minutes=60)
RELATIVE_FEATURE_PREFIX = "relative_to_15m."
RELATIVE_FEATURE_NAMES = tuple(f"{RELATIVE_FEATURE_PREFIX}{name}" for name in BASE_FEATURE_FIELDS)
CONTEXT_FEATURE_NAMES = (
    "time.hour_sin",
    "time.hour_cos",
    "time.weekday_sin",
    "time.weekday_cos",
    "dependency.upstream.latency_delta_ms",
    "dependency.downstream.latency_delta_ms",
    "dependency.upstream.error_rate_delta",
    "dependency.downstream.error_rate_delta",
)
# Keep the model dimensionality proportional to the small local training set.
# Current values preserve absolute service behaviour, relative values expose
# sudden deviations, and a small context set retains time/dependency signals.
MODEL_FEATURE_NAMES = (
    "request_count", "error_rate", "latency_p95_ms", "cpu_average",
    "memory_average_mb", "db_query_p95_ms", "db_query_count", "queue_depth_max",
    "queue_oldest_age_max_seconds", "failed_task_count",
    "relative_to_15m.error_rate", "relative_to_15m.latency_p95_ms",
    "relative_to_15m.db_query_p95_ms", "relative_to_15m.queue_depth_max",
    "dependency.upstream.latency_delta_ms", "dependency.downstream.latency_delta_ms",
    "time.hour_sin", "time.hour_cos",
)
MAX_MODEL_FEATURES = 12
UNIVARIATE_GUARD_MINIMUM_DELTAS = {
    "latency_p95_ms": 100.0,
    "error_rate": 0.05,
    "db_query_p95_ms": 50.0,
    "db_query_count": 100.0,
    "queue_depth_max": 10.0,
    "queue_oldest_age_max_seconds": 30.0,
    "failed_task_count": 1.0,
    # Memory drifts between restarts, so an absolute limit sits far above a
    # sudden allocation; growth against the 15-minute mean exposes it.
    "relative_to_15m.memory_average_mb": 0.15,
}
# A relative guard fires only above the field's normal level: memory refilling
# after a restart grows fast but stays below it, an allocation rises past it.
RELATIVE_GUARD_LEVEL_FIELDS = {
    "relative_to_15m.memory_average_mb": "memory_average_mb",
}


def _guard_value(feature, field: str) -> float | None:
    if field.startswith(RELATIVE_FEATURE_PREFIX):
        return feature_vector(feature, (field,))[0]
    return getattr(feature, field, None)


def calculate_training_diagnostics(
    pipeline: Pipeline,
    vectors: list[list[float | None]],
    *,
    score_threshold: float = 0.0,
) -> dict[str, float | int]:
    """Return finite unsupervised diagnostics without claiming labelled accuracy."""

    raw_scores = -pipeline.decision_function(vectors)
    predicted_anomaly_count = int(np.count_nonzero(raw_scores >= score_threshold))
    sample_count = len(vectors)
    return {
        "predicted_anomaly_count": predicted_anomaly_count,
        "predicted_anomaly_rate": predicted_anomaly_count / sample_count if sample_count else 0.0,
        "score_min": float(np.min(raw_scores)),
        "score_mean": float(np.mean(raw_scores)),
        "score_p50": float(np.percentile(raw_scores, 50)),
        "score_p95": float(np.percentile(raw_scores, 95)),
        "score_max": float(np.max(raw_scores)),
    }


def feature_vector(feature: TelemetryFeature, names: tuple[str, ...] = MODEL_FEATURE_NAMES) -> list[float | None]:
    values: list[float | None] = []
    for name in names:
        if name in BASE_FEATURE_FIELDS or name in EXTRA_FEATURE_FIELDS:
            values.append(getattr(feature, name))
        elif name.startswith(RELATIVE_FEATURE_PREFIX):
            field = name.removeprefix(RELATIVE_FEATURE_PREFIX)
            current = getattr(feature, field)
            baseline = feature.feature_values.get(f"rolling_15m.{field}.mean")
            values.append(
                None
                if current is None or baseline is None
                else (current - baseline) / (abs(baseline) + 1e-6)
            )
        else:
            values.append(feature.feature_values.get(name))
    return values


def select_model_features(
    rows: list[TelemetryFeature], *, candidate_names: tuple[str, ...] = MODEL_FEATURE_NAMES,
) -> tuple[str, ...]:
    """Keep observed, variable columns and avoid duplicate small-sample signals."""

    selected: list[str] = []
    matrix: list[np.ndarray] = []
    for name in candidate_names:
        if name.startswith("time.") and (rows[-1].window_start - rows[0].window_start).total_seconds() < 86400:
            continue
        values = np.asarray([feature_vector(row, (name,))[0] for row in rows], dtype=float)
        finite = np.isfinite(values)
        if np.count_nonzero(finite) < max(10, int(np.ceil(len(rows) * 0.8))):
            continue
        values[~finite] = float(np.median(values[finite]))
        if np.ptp(values) <= 1e-9:
            continue
        if any(abs(float(np.corrcoef(values, prior)[0, 1])) >= 0.98 for prior in matrix):
            continue
        selected.append(name)
        matrix.append(values)
        if len(selected) >= MAX_MODEL_FEATURES:
            break
    if len(selected) < 2:
        raise ValueError("model_training_insufficient_feature_coverage")
    return tuple(selected)


def calculate_univariate_upper_limits(rows: list[TelemetryFeature]) -> dict[str, dict[str, float]]:
    """Calibrate strong one-dimensional guards from clean normal training rows."""

    limits: dict[str, dict[str, float]] = {}
    for field, minimum_delta in UNIVARIATE_GUARD_MINIMUM_DELTAS.items():
        values = np.asarray([
            float(value) for row in rows
            if (value := _guard_value(row, field)) is not None and np.isfinite(value)
            and (field != "error_rate" or 0 <= value <= 1)
        ])
        if not values.size:
            continue
        median = float(np.median(values))
        scaled_mad = float(np.median(np.abs(values - median)) * 1.4826)
        observed_max = float(np.max(values))
        if field in RELATIVE_GUARD_LEVEL_FIELDS:
            level_field = RELATIVE_GUARD_LEVEL_FIELDS[field]
            levels = [
                float(level) for row in rows
                if (level := getattr(row, level_field)) is not None and np.isfinite(level)
            ]
            if not levels:
                continue
            # Restart refills are bounded by the level gate, not by the observed maximum.
            limits[field] = {
                "upper_limit": median + max(8.0 * scaled_mad, minimum_delta),
                "training_median": median,
                "training_scaled_mad": scaled_mad,
                "minimum_delta": minimum_delta,
                "level_field": level_field,
                "level_floor": float(np.percentile(levels, 95)),
            }
            continue
        if field == "error_rate":
            # A few unlabeled 100% error windows must not teach the model that
            # sustained errors are healthy. The latest normal calibration set
            # still reports any resulting false alerts.
            upper_limit = min(1.0, max(
                float(np.percentile(values, 90)) + minimum_delta,
                median + max(8.0 * scaled_mad, minimum_delta),
            ))
        else:
            upper_limit = max(
                observed_max + max(abs(observed_max) * 0.1, minimum_delta * 0.1),
                median + max(8.0 * scaled_mad, minimum_delta),
            )
        limits[field] = {
            "upper_limit": upper_limit,
            "training_median": median,
            "training_scaled_mad": scaled_mad,
            "minimum_delta": minimum_delta,
        }
    return limits


def fit_isolation_components(
    rows, *, contamination: float = 0.05, random_state: int = 42,
    calibration_rows=None, candidate_names: tuple[str, ...] = MODEL_FEATURE_NAMES,
):
    """Fit on early normals and calibrate only on later normal observations."""

    if len(rows) + (len(calibration_rows) if calibration_rows is not None else 0) < 50:
        raise ValueError("model_training_insufficient_samples")
    if calibration_rows is None:
        calibration_count = max(10, int(np.ceil(len(rows) * 0.2)))
        fit_rows, calibration_rows = rows[:-calibration_count], rows[-calibration_count:]
    else:
        fit_rows = rows
    if len(fit_rows) < 40 or len(calibration_rows) < 10:
        raise ValueError("model_training_insufficient_samples")
    names = select_model_features(fit_rows, candidate_names=candidate_names)
    pipeline = Pipeline(steps=(
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("model", IsolationForest(n_estimators=200, contamination=contamination, random_state=random_state, n_jobs=1)),
    ))
    fit_vectors = [feature_vector(row, names) for row in fit_rows]
    calibration_vectors = [feature_vector(row, names) for row in calibration_rows]
    pipeline.fit(fit_vectors)
    calibration_scores = -pipeline.decision_function(calibration_vectors)
    fit_scores = -pipeline.decision_function(fit_vectors)
    percentile = (1.0 - contamination) * 100.0
    threshold = float(max(np.percentile(fit_scores, percentile), np.percentile(calibration_scores, percentile)))
    diagnostics = calculate_training_diagnostics(pipeline, fit_vectors, score_threshold=threshold)
    guards = calculate_univariate_upper_limits(fit_rows)
    calibration_alerts = sum(
        score_isolation_feature(row, pipeline=pipeline, names=names, threshold=threshold, univariate_limits=guards)[0] >= 0
        for row in calibration_rows
    )
    diagnostics.update({
        "fit_sample_count": len(fit_rows),
        "calibration_sample_count": len(calibration_rows),
        "calibration_alert_count": calibration_alerts,
        "calibration_alert_rate": calibration_alerts / len(calibration_rows),
    })
    return pipeline, names, threshold, guards, diagnostics


def _whole_day_suffix(rows: list[TelemetryFeature], minimum_count: int, minimum_before: int):
    """Take complete UTC days from the right without exhausting older history."""

    boundary = len(rows)
    while len(rows) - boundary < minimum_count and boundary:
        day = rows[boundary - 1].window_start.astimezone(UTC).date()
        while boundary and rows[boundary - 1].window_start.astimezone(UTC).date() == day:
            boundary -= 1
    if boundary < minimum_before or len(rows) - boundary < minimum_count:
        return None
    return rows[:boundary], rows[boundary:]


def split_local_training_rows(rows: list[TelemetryFeature]):
    """Prefer independent days; fall back to windows for short local histories."""

    if len(rows) >= 100:
        validation_split = _whole_day_suffix(rows, max(20, int(np.ceil(len(rows) * 0.2))), 50)
        if validation_split is not None:
            before_validation, validation_rows = validation_split
            before_validation = [
                row for row in before_validation
                if row.window_start < validation_rows[0].window_start - ROLLING_HISTORY_EMBARGO
            ]
            calibration_split = _whole_day_suffix(
                before_validation, max(10, int(np.ceil(len(before_validation) * 0.2))), 40,
            )
            if calibration_split is not None:
                fit_rows, calibration_rows = calibration_split
                fit_rows = [
                    row for row in fit_rows
                    if row.window_start < calibration_rows[0].window_start - ROLLING_HISTORY_EMBARGO
                ]
                if len(fit_rows) >= 40:
                    return fit_rows, calibration_rows, validation_rows, "utc_day_purged_60m"

    validation_count = max(20, int(np.ceil(len(rows) * 0.2))) if len(rows) >= 100 else 0
    training_rows = rows[:-validation_count] if validation_count else rows
    validation_rows = rows[-validation_count:] if validation_count else []
    return training_rows, None, validation_rows, "window_fallback"


def score_isolation_feature(feature, *, pipeline, names, threshold, univariate_limits) -> tuple[float, tuple[str, ...]]:
    score = -float(pipeline.decision_function([feature_vector(feature, names)])[0])
    score_margin = score - threshold
    guard_margins = {}
    for field, details in univariate_limits.items():
        value = _guard_value(feature, field)
        if value is None or not np.isfinite(value):
            continue
        if "level_field" in details:
            level = getattr(feature, details["level_field"], None)
            if level is None or not np.isfinite(level) or level <= float(details["level_floor"]):
                continue
        upper_limit = float(details["upper_limit"])
        scale = max(abs(upper_limit), float(details["minimum_delta"]), 1e-9)
        guard_margins[field] = (float(value) - upper_limit) / scale
    reasons = []
    if score_margin >= 0:
        reasons.append("isolation_forest.outlier")
    reasons.extend(f"isolation_forest.univariate_guard.{field}" for field, margin in guard_margins.items() if margin >= 0)
    return max((score_margin, *guard_margins.values()), default=score_margin), tuple(reasons)


def _artifact_root() -> Path:
    root = Path(settings.MODEL_ARTIFACT_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def train_isolation_forest(
    *,
    environment: str,
    service: str,
    start: datetime,
    end: datetime,
    minimum_samples: int = 50,
    contamination: float = 0.05,
    random_state: int = 42,
    candidate_names: tuple[str, ...] = MODEL_FEATURE_NAMES,
    feature_schema_version: str = FEATURE_SCHEMA_V2,
) -> DetectorModel:
    """Train from time-ordered rows outside labelled fault/recovery windows."""

    if environment != "local":
        raise ValueError("model_training_environment_must_be_local")
    if timezone.is_naive(start) or timezone.is_naive(end) or end <= start:
        raise ValueError("model_training_range_invalid")
    if not 0 < contamination <= 0.5:
        raise ValueError("model_contamination_invalid")
    if feature_schema_version not in (FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3):
        raise ValueError("model_feature_schema_invalid")
    rows = list(normal_training_features(
        environment=environment,
        service=service,
        start=start,
        end=end,
        schema_version=feature_schema_version,
    ))
    if len(rows) < minimum_samples:
        raise ValueError("model_training_insufficient_samples")

    fit_or_training_rows, day_calibration_rows, validation_rows, split_strategy = split_local_training_rows(rows)
    pipeline, names, score_threshold, univariate_upper_limits, training_diagnostics = fit_isolation_components(
        fit_or_training_rows, contamination=contamination, random_state=random_state,
        calibration_rows=day_calibration_rows, candidate_names=candidate_names,
    )
    calibration_count = training_diagnostics["calibration_sample_count"]
    calibration_rows = day_calibration_rows or fit_or_training_rows[-calibration_count:]
    fit_rows = fit_or_training_rows if day_calibration_rows is not None else fit_or_training_rows[:-calibration_count]
    training_rows = [*fit_rows, *calibration_rows]
    validation_count = len(validation_rows)
    validation_alerts = sum(
        score_isolation_feature(
            row, pipeline=pipeline, names=names, threshold=score_threshold,
            univariate_limits=univariate_upper_limits,
        )[0] >= 0
        for row in validation_rows
    )
    training_diagnostics.update({
        "validation_sample_count": validation_count,
        "validation_alert_count": validation_alerts,
        "validation_alert_rate": validation_alerts / validation_count if validation_count else None,
        "split_strategy": split_strategy,
        "embargo_window_count": len(rows) - len(training_rows) - validation_count,
        "fit_day_count": len({row.window_start.astimezone(UTC).date() for row in fit_rows}),
        "calibration_day_count": len({row.window_start.astimezone(UTC).date() for row in calibration_rows}),
        "validation_day_count": len({row.window_start.astimezone(UTC).date() for row in validation_rows}),
        "complete_fit_sample_count": sum(row.source_window_count == 5 for row in fit_rows),
        "complete_calibration_sample_count": sum(row.source_window_count == 5 for row in calibration_rows),
        "complete_validation_sample_count": sum(row.source_window_count == 5 for row in validation_rows),
        "excluded_window_count": TelemetryFeature.objects.filter(
            schema_version=feature_schema_version, environment=environment,
            service=service, window_start__gte=start, window_start__lt=end,
        ).count() - len(rows),
    })

    model_version = f"if-{uuid.uuid4().hex}"
    artifact_name = f"{model_version}.joblib"
    artifact_root = _artifact_root()
    artifact_path = artifact_root / artifact_name
    temporary_path = artifact_root / f".{artifact_name}.tmp"
    payload = {
        "detector_type": "isolation_forest",
        "detector_version": ISOLATION_FOREST_VERSION,
        "model_version": model_version,
        "feature_schema_version": feature_schema_version,
        "feature_names": list(names),
        "score_threshold": score_threshold,
        "univariate_upper_limits": univariate_upper_limits,
        "pipeline": pipeline,
    }
    joblib.dump(payload, temporary_path)
    os.replace(temporary_path, artifact_path)
    try:
        return DetectorModel.objects.create(
            model_version=model_version,
            detector_version=ISOLATION_FOREST_VERSION,
            feature_schema_version=feature_schema_version,
            environment=environment,
            service=service,
            status=DetectorModel.Status.TRAINED,
            configuration={
                "minimum_samples": minimum_samples,
                "contamination": contamination,
                "random_state": random_state,
                "n_estimators": 200,
                "score_threshold": score_threshold,
                "univariate_upper_limits": univariate_upper_limits,
                "training_diagnostics": training_diagnostics,
                "fit_sample_count": training_diagnostics["fit_sample_count"],
                "calibration_sample_count": len(calibration_rows),
                "calibration_from": calibration_rows[0].window_start.isoformat(),
                "calibration_until": calibration_rows[-1].window_start.isoformat(),
                "calibration_alert_count": training_diagnostics["calibration_alert_count"],
                "calibration_alert_rate": training_diagnostics["calibration_alert_rate"],
                "split_strategy": split_strategy,
                "feature_selection": "finite_variable_nonredundant.v1",
                "candidate_feature_names": list(candidate_names),
            },
            feature_names=list(names),
            sample_count=len(training_rows),
            trained_from=training_rows[0].window_start,
            trained_until=training_rows[-1].window_start,
            artifact_path=artifact_name,
        )
    except Exception:
        artifact_path.unlink(missing_ok=True)
        raise


@transaction.atomic
def activate_model(model: DetectorModel) -> DetectorModel:
    """Activate exactly one model per local environment/service scope."""

    locked = DetectorModel.objects.select_for_update().get(pk=model.pk)
    if locked.status not in (DetectorModel.Status.TRAINED, DetectorModel.Status.ACTIVE):
        raise ValueError("model_status_not_activatable")
    DetectorModel.objects.filter(
        environment=locked.environment,
        service=locked.service,
        status=DetectorModel.Status.ACTIVE,
    ).exclude(pk=locked.pk).update(status=DetectorModel.Status.RETIRED)
    locked.status = DetectorModel.Status.ACTIVE
    locked.activated_at = timezone.now()
    locked.save(update_fields=("status", "activated_at"))
    return locked


def _load_artifact(model: DetectorModel) -> dict:
    root = _artifact_root()
    artifact_path = (root / model.artifact_path).resolve()
    if artifact_path.parent != root or artifact_path.name != model.artifact_path:
        raise ValueError("model_artifact_path_invalid")
    payload = joblib.load(artifact_path)
    if (
        payload.get("model_version") != model.model_version
        or payload.get("feature_schema_version") != model.feature_schema_version
        or model.feature_schema_version not in (FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3)
        or payload.get("feature_names") != model.feature_names
    ):
        raise ValueError("model_artifact_metadata_mismatch")
    return payload


class IsolationForestDetector:
    def __init__(self, model: DetectorModel) -> None:
        self.model = model
        self.payload = _load_artifact(model)

    def metadata(self) -> DetectorMetadata:
        return DetectorMetadata(
            "isolation_forest",
            self.model.detector_version,
            f"isolation-forest.{self.model.model_version}",
            self.model.model_version,
        )

    def detect(
        self,
        feature: TelemetryFeature,
        *,
        history: list[TelemetryFeature] | None = None,
    ) -> DetectionResult:
        del history
        pipeline = self.payload["pipeline"]
        threshold = float(self.payload.get("score_threshold", 0.0))
        univariate_limits = self.payload.get("univariate_upper_limits") or {}
        combined_margin, reasons = score_isolation_feature(
            feature, pipeline=pipeline, names=tuple(self.model.feature_names),
            threshold=threshold, univariate_limits=univariate_limits,
        )
        is_anomaly = combined_margin >= 0.0
        severity = DetectionDecision.Severity.NORMAL
        if is_anomaly:
            critical_margin = 0.5 if univariate_limits else 0.15
            severity = DetectionDecision.Severity.CRITICAL if combined_margin >= critical_margin else DetectionDecision.Severity.WARNING
        return DetectionResult(
            score=combined_margin if univariate_limits else combined_margin + threshold,
            normalized_score=normalize_signed_score(combined_margin),
            threshold=0.0 if univariate_limits else threshold,
            is_anomaly=is_anomaly,
            severity=severity,
            reasons=reasons,
        )


def score_with_active_model(feature: TelemetryFeature) -> DetectionDecision | None:
    model = DetectorModel.objects.filter(
        environment=feature.environment,
        service=feature.service,
        status=DetectorModel.Status.ACTIVE,
    ).order_by("-activated_at").first()
    if model is None:
        return None
    return persist_detection(feature=feature, detector=IsolationForestDetector(model))
