"""Read-only RE1-OB benchmark using disjoint injection runs for fit and test."""

from __future__ import annotations

import csv
import io
import math
import statistics
import zipfile
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from demo.telemetry_ingestion import BASE_FEATURE_FIELDS, EXTRA_FEATURE_FIELDS

from .isolation_forest import fit_isolation_components, score_isolation_feature


WINDOW_SECONDS = 300
VALID_FIELDS = {
    "request_count": ("workload", "load"),
    "cpu_average": ("cpu",),
    "memory_average_mb": ("mem",),
    "latency_p95_ms": ("latency-90", "latency"),
}


def _safe_number(value: str) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _case_features(archive: zipfile.ZipFile, data_name: str, service: str):
    inject_name = data_name.removesuffix("data.csv") + "inject_time.txt"
    inject_at = int(archive.read(inject_name).decode("ascii").strip())
    if archive.getinfo(data_name).file_size > 5_000_000:
        raise ValueError("external_case_too_large")
    groups: dict[int, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    coverage: set[str] = set()
    with archive.open(data_name) as source:
        reader = csv.DictReader(io.TextIOWrapper(source, encoding="utf-8"))
        if not reader.fieldnames or "time" not in reader.fieldnames:
            raise ValueError("external_case_missing_time")
        columns = {}
        for field, suffixes in VALID_FIELDS.items():
            found = next((f"{service}_{suffix}" for suffix in suffixes if f"{service}_{suffix}" in reader.fieldnames), None)
            if found:
                columns[field] = found
                coverage.add(field)
        if len(columns) < 3:
            raise ValueError("external_case_insufficient_metric_coverage")
        for item in reader:
            timestamp = _safe_number(item["time"])
            if timestamp is None:
                continue
            bin_id = math.floor((timestamp - inject_at) / WINDOW_SECONDS)
            groups[bin_id]["timestamps"].append(timestamp)
            for field, column in columns.items():
                value = _safe_number(item[column])
                if value is not None:
                    groups[bin_id][field].append(value)
    features = []
    previous = []
    for bin_id, values in sorted(groups.items()):
        if len(values["timestamps"]) < 180:
            continue
        start = inject_at + bin_id * WINDOW_SECONDS
        fields = {field: None for field in (*BASE_FEATURE_FIELDS, *EXTRA_FEATURE_FIELDS)}
        for field in columns:
            observed = values.get(field, [])
            if len(observed) < 150:
                continue
            number = float(statistics.median(observed))
            if field == "memory_average_mb":
                number /= 1024 * 1024
            elif field == "latency_p95_ms":
                number *= 1000  # Treat RE1-OB latency as seconds; verify units per source case.
            fields[field] = number
        rolling = {}
        for field in columns:
            past = [row[field] for row in previous[-3:] if row[field] is not None]
            if past:
                rolling[f"rolling_15m.{field}.mean"] = statistics.mean(past)
        previous.append(fields)
        features.append(SimpleNamespace(
            window_start=datetime.fromtimestamp(start, tz=UTC),
            feature_values=rolling, label=int(bin_id >= 0), **fields,
        ))
    return features, coverage


def benchmark_re1_ob(archive_path: str | Path, *, service: str) -> dict:
    """Fit on repeats 1–3, calibrate on 4, test unseen repeat 5."""

    cases: dict[int, list] = defaultdict(list)
    mapped: set[str] = set()
    with zipfile.ZipFile(archive_path) as archive:
        names = [name for name in archive.namelist() if name.endswith("/data.csv") and name.startswith(f"RE1-OB/{service}_")]
        if len(names) != 25:
            raise ValueError("external_benchmark_missing_cases")
        for name in sorted(names):
            repeat = int(name.split("/")[-2])
            if repeat not in range(1, 6):
                raise ValueError("external_benchmark_invalid_repeat")
            rows, coverage = _case_features(archive, name, service)
            mapped.update(coverage)
            cases[repeat].extend(rows)
    fit_rows = [row for repeat in (1, 2, 3) for row in cases[repeat] if row.label == 0]
    calibration_rows = [row for row in cases[4] if row.label == 0]
    test_rows = cases[5]
    if not test_rows or not any(row.label for row in test_rows):
        raise ValueError("external_benchmark_missing_test_labels")
    pipeline, names, threshold, guards, diagnostics = fit_isolation_components(
        fit_rows, calibration_rows=calibration_rows,
    )
    # Test labels are read only after fitting and threshold calibration.
    tp = fp = fn = tn = 0
    for row in test_rows:
        margin, _ = score_isolation_feature(
            row, pipeline=pipeline, names=names, threshold=threshold,
            univariate_limits=guards,
        )
        predicted = margin >= 0
        tp += int(predicted and row.label == 1)
        fp += int(predicted and row.label == 0)
        fn += int(not predicted and row.label == 1)
        tn += int(not predicted and row.label == 0)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "benchmark": "RCAEval RE1-OB", "service": service,
        "split": "repeats 1-3 normal fit; repeat 4 normal calibration; repeat 5 labelled test",
        "window_seconds": WINDOW_SECONDS,
        "mapped_fields": sorted(mapped), "selected_features": list(names),
        "mapping_note": "Median 5-minute proxies; latency is assumed to be seconds, p90/mean is not request p95, and workload/load is not an HTTP request count.",
        "fit_normal_windows": len(fit_rows),
        "calibration_normal_windows": len(calibration_rows),
        "calibration_alert_rate": diagnostics["calibration_alert_rate"],
        "test_normal_windows": tn + fp, "test_fault_windows": tp + fn,
        "true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
        "precision": precision, "recall": recall,
        "f1_score": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }
