"""Read-only, same-window comparison of persisted local detector decisions."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median

from sentinel.detection.base import DetectorMetadata
from sentinel.detection.baseline import MedianMadDetector, StaticThresholdDetector
from sentinel.detection.evaluation import _evaluable_labels
from sentinel.detection.isolation_forest import IsolationForestDetector
from sentinel.models import DetectionDecision, DetectorModel, FaultExperiment, GroundTruthWindow, TelemetryFeature
from sentinel.telemetry_pipeline import FEATURE_SCHEMA_V2, FEATURE_SCHEMA_V3, feature_window_start


def _model_metadata(model: DetectorModel) -> DetectorMetadata:
    return DetectorMetadata(
        detector_type="isolation_forest", detector_version=model.detector_version,
        configuration_version=f"isolation-forest.{model.model_version}",
        model_version=model.model_version,
    )


def _identity(metadata: DetectorMetadata) -> tuple[str, str, str, str]:
    return (
        metadata.detector_type, metadata.detector_version,
        metadata.configuration_version, metadata.model_version,
    )


def _ratio(numerator: int, denominator: int):
    return numerator / denominator if denominator else None


def _clean_control_comparison(*, service, start, end, active, candidate) -> dict:
    """Compare later complete local windows outside any known fault history."""
    if active is None or candidate is None:
        return {"common_windows": 0, "active_alerts": 0, "candidate_alerts": 0,
                "status": "active_or_candidate_unavailable"}
    from sentinel.detection.training_data import FAULT_HISTORY_EMBARGO

    start = max(start, candidate.created_at, candidate.trained_until,
                active.activated_at or active.created_at, active.trained_until)
    if start >= end:
        return {"common_windows": 0, "active_alerts": 0, "candidate_alerts": 0,
                "status": "models_not_ready_in_range"}

    blocked = list(GroundTruthWindow.objects.filter(
        environment="local", window_start__gte=start - FAULT_HISTORY_EMBARGO,
        window_start__lt=end,
        label__in=(GroundTruthWindow.Label.FAULT_ACTIVE, GroundTruthWindow.Label.RECOVERING),
    ).values_list("window_start", flat=True).distinct())
    active_features = list(TelemetryFeature.objects.filter(
        schema_version=FEATURE_SCHEMA_V2, environment="local", service=service,
        window_start__gte=start, window_start__lt=end, source_window_count=5,
    ).order_by("window_start"))
    candidate_features = {
        row.window_start: row for row in TelemetryFeature.objects.filter(
            schema_version=candidate.feature_schema_version, environment="local", service=service,
            window_start__gte=start, window_start__lt=end, source_window_count=5,
        )
    }


    controls = [feature for feature in active_features
                if feature.window_start in candidate_features
                and not any(fault <= feature.window_start <= fault + FAULT_HISTORY_EMBARGO
                            for fault in blocked)]
    decisions = {
        row.feature_id: row for row in DetectionDecision.objects.filter(
            feature__in=controls, detector_type="isolation_forest", model_version=active.model_version,
        )
    }
    common = [feature for feature in controls if feature.pk in decisions]
    detector = IsolationForestDetector(candidate) if common else None
    return {
        "status": "evaluated", "common_windows": len(common),
        "active_alerts": sum(decisions[feature.pk].is_anomaly for feature in common),
        "candidate_alerts": sum(detector.detect(candidate_features[feature.window_start]).is_anomaly
                                for feature in common),
        "first_window": common[0].window_start.astimezone(UTC).isoformat() if common else None,
        "last_window": common[-1].window_start.astimezone(UTC).isoformat() if common else None,
        "assumption": "local workload outside recorded fault/recovery plus 60-minute history; not externally labelled",
    }


def _primary_fault_window(experiment: FaultExperiment, label: GroundTruthWindow) -> bool:
    """A nearly full injected interval, never a short boundary overlap."""
    if label.label != GroundTruthWindow.Label.FAULT_ACTIVE or experiment.started_at is None:
        return False
    planned_end = experiment.expires_at or experiment.started_at + timedelta(seconds=experiment.duration_seconds)
    active_end = min(planned_end, experiment.stopped_at) if experiment.stopped_at else planned_end
    overlap = (min(label.window_start + timedelta(minutes=5), active_end)
               - max(label.window_start, experiment.started_at)).total_seconds()
    return overlap >= 240


def _measured_fault_effect(experiment, primary_labels, features, candidate_features) -> bool:
    """Require the injected metric to move in a complete primary window."""
    if not primary_labels:
        return False
    baseline_start = feature_window_start(experiment.started_at) - timedelta(minutes=5)
    schema = FEATURE_SCHEMA_V3 if experiment.fault_type == FaultExperiment.FaultType.QUEUE_BACKLOG else FEATURE_SCHEMA_V2
    baseline = TelemetryFeature.objects.filter(
        schema_version=schema, environment="local", service=experiment.service,
        window_start=baseline_start, source_window_count=5,
    ).first()
    if baseline is None:
        return False
    field, minimum_change = {
        FaultExperiment.FaultType.QUEUE_BACKLOG: ("queue_depth_max", 0.0),
        FaultExperiment.FaultType.HIGH_LATENCY: ("latency_p95_ms", 25.0),
        FaultExperiment.FaultType.ERROR_BURST: ("error_rate", 0.01),
        FaultExperiment.FaultType.DATABASE_SLOWDOWN: ("db_query_p95_ms", 25.0),
        FaultExperiment.FaultType.CPU_SPIKE: ("cpu_average", 5.0),
        # Many short queries move the count, not the per-query p95.
        FaultExperiment.FaultType.DATABASE_LOAD: ("db_query_count", 100.0),
        FaultExperiment.FaultType.MEMORY_PRESSURE: ("memory_average_mb", 4.0),
        FaultExperiment.FaultType.TASK_FAILURE: ("failed_task_count", 0.0),
    }.get(experiment.fault_type, (None, None))
    if field is None or getattr(baseline, field) is None:
        return False
    rows = candidate_features if schema == FEATURE_SCHEMA_V3 else features
    return any(
        getattr(rows[label.window_start], field) is not None
        and getattr(rows[label.window_start], field) > getattr(baseline, field) + minimum_change
        for label in primary_labels
    )


def compare_service_experiments(*, service: str, start: datetime, end: datetime, candidate=None, extra_methods=None, bound_labels=False) -> dict:
    """Use only complete labelled windows with every requested decision present."""
    extra_methods = extra_methods or {}
    active = DetectorModel.objects.filter(
        environment="local", service=service, detector_type="isolation_forest",
        status=DetectorModel.Status.ACTIVE,
    ).order_by("-activated_at", "-created_at").first()
    methods = {
        "static_threshold": StaticThresholdDetector().metadata(),
        "median_mad": MedianMadDetector().metadata(),
    }
    if active is not None:
        methods["active_isolation_forest"] = _model_metadata(active)
    if candidate is not None:
        methods["candidate_isolation_forest"] = _model_metadata(candidate)
    for role, (metadata, _score) in extra_methods.items():
        if role in methods:
            raise ValueError("comparison_method_role_duplicate")
        methods[role] = metadata
    model_ready_times = []
    if active is not None:
        model_ready_times.append(max(active.activated_at or active.created_at, active.trained_until))
    if candidate is not None:
        model_ready_times.append(max(candidate.created_at, candidate.trained_until))
    model_available_at = max(model_ready_times, default=None)
    experiments = list(FaultExperiment.objects.filter(
        environment="local", service=service, status=FaultExperiment.Status.COMPLETED,
        started_at__gte=start, started_at__lt=end,
    ).order_by("started_at", "id"))
    excluded_before_model = sum(
        experiment.started_at is None or (
            model_available_at is not None and experiment.started_at <= model_available_at
        )
        for experiment in experiments
    )
    retained = [
        experiment for experiment in experiments
        if experiment.started_at is not None
        and (model_available_at is None or experiment.started_at > model_available_at)
    ]
    candidate_detector = IsolationForestDetector(candidate) if candidate is not None and retained else None
    totals = {role: {key: 0 for key in ("tp", "fp", "tn", "fn")} for role in methods}
    delays = defaultdict(list)
    detected_experiments = defaultdict(int)
    missing_decisions = {role: 0 for role in methods}
    rows = []
    total_evaluable = total_complete = total_common = 0
    fault_experiments_with_common_windows = 0
    for experiment in retained:
        labels = _evaluable_labels(experiment)
        if bound_labels:
            labels = [label for label in labels if start <= label.window_start < end]
        starts = [label.window_start for label in labels]
        features = {
            feature.window_start: feature for feature in TelemetryFeature.objects.filter(
                schema_version=FEATURE_SCHEMA_V2, environment="local", service=service,
                window_start__in=starts, source_window_count=5,
            )
        }
        candidate_features = features
        if candidate is not None and candidate.feature_schema_version == FEATURE_SCHEMA_V3:
            candidate_features = {
                feature.window_start: feature for feature in TelemetryFeature.objects.filter(
                    schema_version=FEATURE_SCHEMA_V3, environment="local", service=service,
                    window_start__in=starts, source_window_count=5,
                )
            }
        complete_labels = [
            label for label in labels
            if label.window_start in features and label.window_start in candidate_features
        ]
        decisions = {
            (decision.feature.window_start, decision.detector_type, decision.detector_version,
             decision.configuration_version, decision.model_version): decision
            for decision in DetectionDecision.objects.filter(
                environment="local", service=service,
                feature_id__in=[features[label.window_start].pk for label in complete_labels],
            ).select_related("feature")
        }
        if candidate_detector is not None:
            candidate_identity = _identity(methods["candidate_isolation_forest"])
            for feature in (candidate_features[label.window_start] for label in complete_labels):
                decisions[(feature.window_start, *candidate_identity)] = candidate_detector.detect(feature)
        for role, (metadata, score) in extra_methods.items():
            identity = _identity(metadata)
            for feature in features.values():
                decisions[(feature.window_start, *identity)] = score(feature)
        for role, metadata in methods.items():
            missing_decisions[role] += sum(
                (label.window_start, *_identity(metadata)) not in decisions for label in complete_labels
            )
        common = [
            label for label in complete_labels
            if all((label.window_start, *_identity(metadata)) in decisions for metadata in methods.values())
        ]
        primary = [label for label in common if _primary_fault_window(experiment, label)]
        measured_effect = _measured_fault_effect(experiment, primary, features, candidate_features)
        # A queue burst must reach the candidate's corrected feature vector;
        # an unrelated alarm on a zero-valued queue vector is inconclusive.
        queue_signal_verified = True
        if experiment.fault_type == FaultExperiment.FaultType.QUEUE_BACKLOG and candidate is not None:
            queue_signal_verified = candidate.feature_schema_version == FEATURE_SCHEMA_V3 and any(
                (candidate_features[label.window_start].queue_depth_max or 0) > 0
                and (candidate_features[label.window_start].queue_oldest_age_max_seconds or 0) > 0
                for label in common if _primary_fault_window(experiment, label)
            )
        common = [
            label for label in common if label.label == GroundTruthWindow.Label.NORMAL
            or (queue_signal_verified and measured_effect and _primary_fault_window(experiment, label))
        ]
        total_evaluable += len(labels)
        total_complete += len(complete_labels)
        total_common += len(common)
        common_faults = [label for label in common if label.label == GroundTruthWindow.Label.FAULT_ACTIVE]
        if common_faults:
            fault_experiments_with_common_windows += 1
        experiment_metrics = {}
        first_fault = next((label.window_start for label in labels if label.label == GroundTruthWindow.Label.FAULT_ACTIVE), None)
        for role, metadata in methods.items():
            counts = {key: 0 for key in ("tp", "fp", "tn", "fn")}
            first_detected = None
            for label in common:
                predicted = decisions[(label.window_start, *_identity(metadata))].is_anomaly
                fault = label.label == GroundTruthWindow.Label.FAULT_ACTIVE
                key = "tp" if fault and predicted else "fn" if fault else "fp" if predicted else "tn"
                counts[key] += 1
                totals[role][key] += 1
                if fault and predicted and first_detected is None:
                    first_detected = label.window_start
            if first_detected is not None and first_fault is not None:
                delays[role].append(max(0.0, (first_detected - first_fault).total_seconds()))
                detected_experiments[role] += 1
            experiment_metrics[role] = counts
        rows.append({
            "experiment_id": str(experiment.pk), "fault_type": experiment.fault_type,
            "started_at": experiment.started_at.astimezone(UTC).isoformat(),
            "evaluable_label_windows": len(labels), "complete_source_windows": len(complete_labels),
            "common_windows": len(common), "common_fault_windows": len(common_faults),
            "measured_effect_verified": measured_effect,
            "queue_signal_verified": queue_signal_verified if experiment.fault_type == FaultExperiment.FaultType.QUEUE_BACKLOG else None,
            "counts": experiment_metrics,
        })
    results = {}
    for role, counts in totals.items():
        tp, fp, tn, fn = (counts[key] for key in ("tp", "fp", "tn", "fn"))
        results[role] = {
            "identity": dict(zip(("detector_type", "detector_version", "configuration_version", "model_version"), _identity(methods[role]))),
            "evaluated_windows": tp + fp + tn + fn,
            "fault_windows": tp + fn, "normal_windows": fp + tn,
            "true_positive": tp, "false_positive": fp, "true_negative": tn, "false_negative": fn,
            "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn),
            "f1_score": _ratio(2 * tp, 2 * tp + fp + fn),
            "false_positive_rate": _ratio(fp, fp + tn),
            "detected_experiments": detected_experiments[role],
            "missed_experiments": fault_experiments_with_common_windows - detected_experiments[role],
            "median_detection_delay_seconds": median(delays[role]) if delays[role] else None,
        }
    return {
        "schema_version": "detector-comparison.v1", "environment": "local", "service": service,
        "start": start.astimezone(UTC).isoformat(), "end": end.astimezone(UTC).isoformat(),
        "active_model_version": active.model_version if active else None,
        "active_model_status": "available" if active else "blocked_no_active_model",
        "candidate_model_version": candidate.model_version if candidate else None,
        "candidate_status": candidate.status if candidate else "not_supplied",
        "experiment_support": {
            "completed_in_range": len(experiments), "excluded_before_model_creation": excluded_before_model,
            "eligible_experiments": len(retained),
            "experiments_with_common_fault_windows": fault_experiments_with_common_windows,
            "evaluable_label_windows": total_evaluable,
            "complete_source_windows": total_complete,
            "common_decision_windows": total_common,
            "missing_decisions_by_method": dict(missing_decisions),
        },
        "methods": results,
        "experiments": rows,
        "clean_controls": _clean_control_comparison(
            service=service, start=start, end=end, active=active, candidate=candidate,
        ) if candidate is not None else None,
    }
