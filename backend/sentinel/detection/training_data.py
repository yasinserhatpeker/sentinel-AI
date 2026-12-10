"""Ground-truth-aware feature selection for model training and readiness."""

from __future__ import annotations

from datetime import datetime, timedelta

from django.db.models import Exists, OuterRef, Q, QuerySet

from sentinel.models import FaultExperiment, GroundTruthWindow, TelemetryFeature
from sentinel.telemetry_pipeline import (
    FEATURE_SCHEMA_V2,
    FEATURE_SCHEMA_V3,
    FEATURE_V2_ROLLING_WINDOWS,
    FEATURE_WINDOW_MINUTES,
    feature_window_start,
)


FAULT_HISTORY_EMBARGO = timedelta(minutes=max(FEATURE_V2_ROLLING_WINDOWS) * FEATURE_WINDOW_MINUTES)


def normal_training_features(
    *,
    environment: str,
    service: str,
    start: datetime,
    end: datetime,
    schema_version: str = FEATURE_SCHEMA_V2,
) -> QuerySet[TelemetryFeature]:
    """Return sufficiently observed candidates outside system-wide fault truth.

    Baseline detector decisions intentionally do not filter this queryset. They
    are predictions to compare, not labels that may define another model's
    training population.
    """

    if schema_version not in (FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3):
        raise ValueError("training_feature_schema_invalid")
    non_normal_history = GroundTruthWindow.objects.filter(
        environment=environment,
        window_start__gte=OuterRef("window_start") - FAULT_HISTORY_EMBARGO,
        window_start__lte=OuterRef("window_start"),
        label__in=(
            GroundTruthWindow.Label.FAULT_ACTIVE,
            GroundTruthWindow.Label.RECOVERING,
        ),
    )
    candidates = (
        TelemetryFeature.objects.filter(
            schema_version=schema_version,
            environment=environment,
            service=service,
            window_start__gte=start,
            window_start__lt=end,
            # Sparse windows and sustained HTTP failures are poor examples of
            # healthy five-minute behaviour, even without an experiment label.
            source_window_count__gte=3,
        )
        .filter(Q(error_rate__isnull=True) | Q(error_rate__gte=0, error_rate__lt=0.1))
        .filter(~Exists(non_normal_history))
        .order_by("window_start", "id")
    )
    # Ground truth is materialized when an experiment stops. Until then,
    # prevent the active fault and its downstream effects from entering a
    # concurrent retraining run as supposedly normal observations.
    active_started_at = (
        FaultExperiment.objects.filter(
            environment=environment,
            status=FaultExperiment.Status.ACTIVE,
            started_at__isnull=False,
        )
        .order_by("started_at")
        .values_list("started_at", flat=True)
        .first()
    )
    if active_started_at is not None:
        candidates = candidates.filter(window_start__lt=feature_window_start(active_started_at))
    return candidates
