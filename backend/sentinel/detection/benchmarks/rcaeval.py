"""Read-only RCAEval benchmark using disjoint injection repetitions for fit and test."""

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

from sentinel.telemetry_pipeline import BASE_FEATURE_FIELDS, EXTRA_FEATURE_FIELDS

from .external_metrics import DEFAULT_CONTAMINATION, RobustZBaseline, case_result, summarize
from ..isolation_forest import fit_isolation_components, score_isolation_feature


WINDOW_SECONDS = 300
# Archive prefix, metric file, repetitions, per-file size limit and the training case pool.
# RE1-OB keeps its original behaviour: a service trains only on its own cases.
SUBSETS = {
    "RE1-OB": {"metric_file": "data.csv", "repeats": 5, "max_bytes": 5_000_000, "case_pool": "service"},
    # SS/TT data.csv holds raw Prometheus/Istio names; simple_* files hold the same values
    # under <service>_cpu/_mem/_workload/_latency-90, the naming RE1-OB uses.
    "RE1-SS": {"metric_file": "simple_data.csv", "repeats": 5, "max_bytes": 40_000_000, "case_pool": "all"},
    "RE1-TT": {"metric_file": "simple_data.csv", "repeats": 5, "max_bytes": 40_000_000, "case_pool": "all"},
    "RE2-SS": {"metric_file": "simple_metrics.csv", "repeats": 3, "max_bytes": 40_000_000, "case_pool": "all"},
    "RE2-TT": {"metric_file": "simple_metrics.csv", "repeats": 3, "max_bytes": 40_000_000, "case_pool": "all"},
}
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


def _case_features(archive: zipfile.ZipFile, data_name: str, service: str, *, max_bytes: int = 5_000_000):
    inject_name = data_name.rsplit("/", 1)[0] + "/inject_time.txt"
    inject_at = int(archive.read(inject_name).decode("ascii").strip())
    if archive.getinfo(data_name).file_size > max_bytes:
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


def _subset_config(subset: str) -> dict:
    if subset not in SUBSETS:
        raise ValueError("external_benchmark_unknown_subset")
    return SUBSETS[subset]


def _list_cases(archive: zipfile.ZipFile, subset: str) -> list[tuple[str, str, int]]:
    """Return (metric file, root service, repetition) for every case of the subset."""

    config = _subset_config(subset)
    cases = []
    for name in archive.namelist():
        parts = name.split("/")
        if len(parts) != 4 or parts[0] != subset or parts[3] != config["metric_file"]:
            continue
        root, separator, _fault = parts[1].rpartition("_")
        if not separator or not root:
            raise ValueError("external_benchmark_invalid_case_name")
        try:
            repeat = int(parts[2])
        except ValueError as error:
            raise ValueError("external_benchmark_invalid_repeat") from error
        if repeat not in range(1, config["repeats"] + 1):
            raise ValueError("external_benchmark_invalid_repeat")
        cases.append((name, root, repeat))
    return sorted(cases)


def _validate_cases(cases, subset: str, service: str) -> None:
    repeats = set(range(1, _subset_config(subset)["repeats"] + 1))
    own = [case for case in cases if case[1] == service]
    if subset == "RE1-OB" and len(own) != 25:
        raise ValueError("external_benchmark_missing_cases")
    if not own:
        raise ValueError("external_benchmark_missing_cases")
    by_case: dict[str, set[int]] = defaultdict(set)
    for name, _root, repeat in cases:
        by_case[name.split("/")[1]].add(repeat)
    if any(found != repeats for found in by_case.values()):
        raise ValueError("external_benchmark_missing_repeats")


def _folds(subset: str, rotate: bool) -> list[dict]:
    count = _subset_config(subset)["repeats"]
    if not rotate:
        if count == 5:
            return [{"fit": (1, 2, 3), "calibration": 4, "test": 5}]
        return [{"fit": tuple(range(1, count - 1)), "calibration": count - 1, "test": count}]
    folds = []
    for test in range(1, count + 1):
        calibration = (test % count) + 1
        folds.append({
            "fit": tuple(repeat for repeat in range(1, count + 1) if repeat not in {test, calibration}),
            "calibration": calibration, "test": test,
        })
    return folds


def _score(rows, pipeline, names, threshold, guards) -> dict:
    counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for row in rows:
        margin, _ = score_isolation_feature(
            row, pipeline=pipeline, names=names, threshold=threshold,
            univariate_limits=guards,
        )
        predicted = margin >= 0
        if predicted:
            counts["tp" if row.label == 1 else "fp"] += 1
        else:
            counts["fn" if row.label == 1 else "tn"] += 1
    return counts


def describe_rcaeval_structure(archive_path: str | Path, *, service: str, subset: str = "RE1-OB") -> dict:
    """Count cases, windows and mapped fields without fitting or scoring anything."""

    config = _subset_config(subset)
    with zipfile.ZipFile(archive_path) as archive:
        cases = _list_cases(archive, subset)
        _validate_cases(cases, subset, service)
        pool = cases if config["case_pool"] == "all" else [case for case in cases if case[1] == service]
        mapped: set[str] = set()
        normal = fault = own_cases = 0
        for name, root, _repeat in pool:
            rows, coverage = _case_features(archive, name, service, max_bytes=config["max_bytes"])
            mapped.update(coverage)
            normal += sum(1 for row in rows if row.label == 0)
            if root == service:
                own_cases += 1
                fault += sum(1 for row in rows if row.label == 1)
    return {
        "benchmark": f"RCAEval {subset}", "subset": subset, "service": service,
        "services": sorted({case[1] for case in cases}),
        "case_count": len(cases), "service_case_count": own_cases,
        "case_pool": config["case_pool"], "repeats": config["repeats"],
        "pool_normal_windows": normal, "service_fault_windows": fault,
        "mapped_fields": sorted(mapped),
        "note": "Structure only: no model was fitted and no window was scored.",
    }


def _predict(row, pipeline, names, threshold, guards) -> bool:
    margin, _ = score_isolation_feature(
        row, pipeline=pipeline, names=names, threshold=threshold, univariate_limits=guards,
    )
    return margin >= 0


def benchmark_rcaeval(
    archive_path: str | Path, *, service: str, subset: str = "RE1-OB", rotate: bool = False,
    contamination: float | None = None,
) -> dict:
    """Fit and calibrate on normal windows of training repetitions, test unseen ones."""

    config = _subset_config(subset)
    if contamination is not None and not 0 < contamination < 0.5:
        raise ValueError("external_benchmark_invalid_contamination")
    all_cases = config["case_pool"] == "all"
    extended = not (subset == "RE1-OB" and not rotate and contamination is None)
    fit_options = {} if contamination is None else {"contamination": contamination}
    rows_by_case: dict[tuple[str, str, int], list] = {}
    mapped: set[str] = set()
    with zipfile.ZipFile(archive_path) as archive:
        cases = _list_cases(archive, subset)
        _validate_cases(cases, subset, service)
        pool = cases if all_cases else [case for case in cases if case[1] == service]
        for case in pool:
            rows, coverage = _case_features(archive, case[0], service, max_bytes=config["max_bytes"])
            mapped.update(coverage)
            rows_by_case[case] = rows

    def normal_rows(repeats):
        # Only pre-injection windows: post-injection windows of other roots have no label.
        # Ordered by repetition, then case name, as the original RE1-OB split fitted them.
        return [row for repeat in repeats for case, rows in rows_by_case.items()
                if case[2] == repeat for row in rows if row.label == 0]

    fold_reports = []
    totals = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    case_results = []
    pool_normal = pool_alerts = 0
    for fold in _folds(subset, rotate):
        fit_rows = normal_rows(fold["fit"])
        calibration_rows = normal_rows((fold["calibration"],))
        test_cases = [(case, rows) for case, rows in rows_by_case.items()
                      if case[1] == service and case[2] == fold["test"]]
        test_rows = [row for _, rows in test_cases for row in rows]
        if not test_rows or not any(row.label for row in test_rows):
            raise ValueError("external_benchmark_missing_test_labels")
        pipeline, names, threshold, guards, diagnostics = fit_isolation_components(
            fit_rows, calibration_rows=calibration_rows, **fit_options,
        )
        baseline = RobustZBaseline(fit_rows, calibration_rows, **fit_options) if extended else None
        # Test labels are read only after fitting and threshold calibration.
        counts = _score(test_rows, pipeline, names, threshold, guards)
        pool_counts = _score(normal_rows((fold["test"],)), pipeline, names, threshold, guards)
        if extended:
            for case, rows in test_cases:
                case_results.append(case_result(
                    case=case[0].rsplit("/", 1)[0], fault=case[0].split("/")[1].rpartition("_")[2],
                    labels=[row.label for row in rows],
                    model=[_predict(row, pipeline, names, threshold, guards) for row in rows],
                    baseline=[baseline.predict(row) for row in rows],
                ))
        for key in totals:
            totals[key] += counts[key]
        pool_normal += pool_counts["fp"] + pool_counts["tn"]
        pool_alerts += pool_counts["fp"]
        fold_reports.append({
            "fit_repeats": list(fold["fit"]), "calibration_repeat": fold["calibration"],
            "test_repeat": fold["test"], "selected_features": list(names),
            "fit_normal_windows": len(fit_rows), "calibration_normal_windows": len(calibration_rows),
            "calibration_alert_rate": diagnostics["calibration_alert_rate"],
            "true_positive": counts["tp"], "false_positive": counts["fp"],
            "false_negative": counts["fn"], "true_negative": counts["tn"],
            "all_case_normal_windows": pool_counts["fp"] + pool_counts["tn"],
            "all_case_false_alerts": pool_counts["fp"],
        })
    tp, fp, fn, tn = totals["tp"], totals["fp"], totals["fn"], totals["tn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    single = len(fold_reports) == 1
    if subset == "RE1-OB" and not rotate:
        split = "repeats 1-3 normal fit; repeat 4 normal calibration; repeat 5 labelled test"
    elif single:
        fold = fold_reports[0]
        split = (f"repeats {fold['fit_repeats']} normal fit; repeat {fold['calibration_repeat']} "
                 f"normal calibration; repeat {fold['test_repeat']} labelled test")
    else:
        split = ("leave one repetition out: fold k tests repeat k, calibrates on repeat (k mod n)+1 "
                 "and fits on the rest; counts are summed over folds")
    report = {
        "benchmark": f"RCAEval {subset}", "service": service,
        "split": split,
        "window_seconds": WINDOW_SECONDS,
        "mapped_fields": sorted(mapped), "selected_features": fold_reports[0]["selected_features"],
        "mapping_note": "Median 5-minute proxies; latency is assumed to be seconds, p90/mean is not request p95, and workload/load is not an HTTP request count.",
        "fit_normal_windows": sum(fold["fit_normal_windows"] for fold in fold_reports),
        "calibration_normal_windows": sum(fold["calibration_normal_windows"] for fold in fold_reports),
        "calibration_alert_rate": (
            fold_reports[0]["calibration_alert_rate"] if single
            else statistics.mean(fold["calibration_alert_rate"] for fold in fold_reports)
        ),
        "test_normal_windows": tn + fp, "test_fault_windows": tp + fn,
        "true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
        "precision": precision, "recall": recall,
        "f1_score": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }
    if not extended:
        return report
    report.update({
        "subset": subset, "case_pool": config["case_pool"], "folds": fold_reports,
        "contamination": DEFAULT_CONTAMINATION if contamination is None else contamination,
        "all_case_normal_windows": pool_normal, "all_case_false_alerts": pool_alerts,
        "all_case_false_alert_rate": pool_alerts / pool_normal if pool_normal else 0.0,
        **summarize(case_results, WINDOW_SECONDS),
    })
    return report


def benchmark_re1_ob(archive_path: str | Path, *, service: str) -> dict:
    """Fit on repeats 1–3, calibrate on 4, test unseen repeat 5."""

    return benchmark_rcaeval(archive_path, service=service, subset="RE1-OB")
