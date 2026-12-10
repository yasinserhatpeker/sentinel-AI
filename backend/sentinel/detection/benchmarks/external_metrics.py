"""Shared reporting for offline external benchmarks: a simple baseline, case-level
detection, per-fault breakdown and bootstrap intervals. Nothing here changes the model."""

from __future__ import annotations

import math
import random
import statistics
from collections import defaultdict

from sentinel.telemetry_pipeline import BASE_FEATURE_FIELDS

BOOTSTRAP_SAMPLES = 1000
BOOTSTRAP_SEED = 42
DEFAULT_CONTAMINATION = 0.05


def rates(counts: dict) -> dict:
    tp, fp, fn, tn = counts["tp"], counts["fp"], counts["fn"], counts["tn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
        "precision": precision, "recall": recall,
        "f1_score": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }


def empty_counts() -> dict:
    return {"tp": 0, "fp": 0, "fn": 0, "tn": 0}


def add(counts: dict, label: int, predicted: bool) -> None:
    if predicted:
        counts["tp" if label else "fp"] += 1
    else:
        counts["fn" if label else "tn"] += 1


class RobustZBaseline:
    """Per-field robust z-score (median, 1.4826·MAD) on the same normal windows as the model.

    The alarm threshold on max |z| is calibrated like the model's: the higher of the fit and
    calibration (1 − contamination) percentiles."""

    def __init__(self, fit_rows, calibration_rows, *, contamination: float = DEFAULT_CONTAMINATION):
        self.centres: dict[str, tuple[float, float]] = {}
        for field in BASE_FEATURE_FIELDS:
            values = [value for row in fit_rows if (value := getattr(row, field, None)) is not None
                      and math.isfinite(value)]
            if len(values) < 10:
                continue
            median = statistics.median(values)
            scale = 1.4826 * statistics.median(abs(value - median) for value in values)
            if scale <= 1e-9:
                scale = statistics.pstdev(values)
            if scale <= 1e-9:
                continue
            self.centres[field] = (median, scale)
        if not self.centres:
            raise ValueError("baseline_insufficient_feature_coverage")
        percentile = (1.0 - contamination) * 100.0
        self.threshold = max(
            _percentile([self.score(row) for row in fit_rows], percentile),
            _percentile([self.score(row) for row in calibration_rows], percentile),
        )

    def score(self, row) -> float:
        scores = [abs(value - median) / scale for field, (median, scale) in self.centres.items()
                  if (value := getattr(row, field, None)) is not None and math.isfinite(value)]
        return max(scores) if scores else 0.0

    def predict(self, row) -> bool:
        return self.score(row) > self.threshold


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * percentile / 100.0
    lower, upper = math.floor(position), math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def case_result(*, case: str, fault: str, labels, model, baseline) -> dict:
    """Window predictions of one test case, in time order."""

    model_counts, baseline_counts = empty_counts(), empty_counts()
    for label, predicted_model, predicted_baseline in zip(labels, model, baseline):
        add(model_counts, label, predicted_model)
        add(baseline_counts, label, predicted_baseline)
    fault_flags = [predicted for label, predicted in zip(labels, model) if label]
    first = next((index for index, predicted in enumerate(fault_flags) if predicted), None)
    baseline_fault_flags = [predicted for label, predicted in zip(labels, baseline) if label]
    return {
        "case": case, "fault": fault,
        "model": model_counts, "baseline": baseline_counts,
        "detected": first is not None,
        "detection_delay_windows": first,
        "pre_injection_alarm": any(predicted for label, predicted in zip(labels, model) if not label),
        "baseline_detected": any(baseline_fault_flags),
    }


def _sum(results, key) -> dict:
    total = empty_counts()
    for result in results:
        for name in total:
            total[name] += result[key][name]
    return total


def bootstrap_f1(results, key: str = "model") -> list[float]:
    """95% interval of window F1, resampling whole test cases with replacement."""

    if not results:
        return [0.0, 0.0]
    generator = random.Random(BOOTSTRAP_SEED)
    samples = []
    for _ in range(BOOTSTRAP_SAMPLES):
        drawn = [results[generator.randrange(len(results))] for _ in results]
        samples.append(rates(_sum(drawn, key))["f1_score"])
    return [_percentile(samples, 2.5), _percentile(samples, 97.5)]


def summarize(results, window_seconds: int) -> dict:
    """Case-level detection, per-fault breakdown, baseline and bootstrap interval."""

    detected = [result for result in results if result["detected"]]
    delays = [result["detection_delay_windows"] * window_seconds / 60 for result in detected]
    by_fault: dict[str, list] = defaultdict(list)
    for result in results:
        by_fault[result["fault"]].append(result)
    return {
        "f1_95_interval": bootstrap_f1(results),
        "case_level": {
            "test_cases": len(results),
            "detected_cases": len(detected),
            "case_detection_rate": len(detected) / len(results) if results else 0.0,
            "median_detection_delay_minutes": statistics.median(delays) if delays else None,
            "cases_with_pre_injection_alarm": sum(result["pre_injection_alarm"] for result in results),
        },
        "by_fault": {
            fault: {
                **rates(_sum(items, "model")),
                "test_cases": len(items),
                "detected_cases": sum(item["detected"] for item in items),
            }
            for fault, items in sorted(by_fault.items())
        },
        "baseline_robust_z": {
            **rates(_sum(results, "baseline")),
            "f1_95_interval": bootstrap_f1(results, "baseline"),
            "detected_cases": sum(result["baseline_detected"] for result in results),
            "note": "Per-field median/MAD z-score on the same normal windows, threshold calibrated like the model.",
        },
    }
