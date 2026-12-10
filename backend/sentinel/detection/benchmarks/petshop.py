"""Read-only PetShop benchmark: fit on the no-issue period, score every issue of one root node."""

from __future__ import annotations

import csv
import json
import math
import statistics
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from sentinel.telemetry_pipeline import BASE_FEATURE_FIELDS, EXTRA_FEATURE_FIELDS
from sentinel.telemetry_pipeline.features import _cyclic_time_values

from .external_metrics import DEFAULT_CONTAMINATION, RobustZBaseline, case_result, rates, summarize
from ..isolation_forest import fit_isolation_components, score_isolation_feature


WINDOW_SECONDS = 300
SCENARIOS = ("low_traffic", "high_traffic", "temporal_traffic1", "temporal_traffic2")
SPLITS = ("train", "test")
MAX_FILE_BYTES = 50_000_000
# Preferred statistics, first match wins. Latency takes the highest quantile up to p95.
FIELD_SOURCES = {
    "request_count": ("requests", ("Sum", "Average")),
    "latency_p95_ms": ("latency", ("p95", "p90", "p50", "Average")),
    "error_rate": ("availability", ("Average",)),
}
FIT_SHARE = 0.8


def _number(value: str) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def read_metrics(path: Path) -> tuple[list[tuple[str, str, str]], list[tuple[float, list[str]]]]:
    """Return (node, metric, statistic) per column and (timestamp, cells) per data row."""

    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("external_case_too_large")
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.reader(source)
        try:
            nodes, metrics, statistics_row = next(reader), next(reader), next(reader)
        except StopIteration as error:
            raise ValueError("petshop_metrics_missing_header") from error
        if not (len(nodes) == len(metrics) == len(statistics_row)) or len(nodes) < 2:
            raise ValueError("petshop_metrics_invalid_header")
        columns = list(zip(nodes[1:], metrics[1:], statistics_row[1:]))
        rows = []
        for cells in reader:
            timestamp = _number(cells[0]) if cells else None
            if timestamp is None:
                continue  # e.g. the "unix_timestamp" index-name row
            rows.append((timestamp, cells[1:]))
    rows.sort(key=lambda item: item[0])
    return columns, rows


def map_columns(columns, node: str) -> dict[str, tuple[int, str]]:
    """Pick one source column per local field for this node."""

    mapped = {}
    for field, (metric, preferred) in FIELD_SOURCES.items():
        for statistic in preferred:
            index = next((i for i, column in enumerate(columns) if column == (node, metric, statistic)), None)
            if index is not None:
                mapped[field] = (index, f"{metric}.{statistic}")
                break
    if len(mapped) < 2:
        raise ValueError("petshop_insufficient_metric_coverage")
    return mapped


def availability_is_percent(rows, mapped) -> bool:
    """Availability is a fraction or a percentage; decided once from the no-issue period."""

    if "error_rate" not in mapped:
        return False
    index = mapped["error_rate"][0]
    observed = [value for _, cells in rows if (value := _number(cells[index])) is not None]
    return bool(observed) and max(observed) > 1.0


def build_features(rows, mapped, *, percent: bool, inject_at: float | None = None) -> list:
    features = []
    previous = []
    for timestamp, cells in rows:
        fields = {field: None for field in (*BASE_FEATURE_FIELDS, *EXTRA_FEATURE_FIELDS)}
        for field, (index, _) in mapped.items():
            value = _number(cells[index]) if index < len(cells) else None
            if value is None:
                continue
            if field == "error_rate":
                value = (100.0 - value) / 100.0 if percent else 1.0 - value
            fields[field] = value
        if all(fields[field] is None for field in mapped):
            continue
        start = datetime.fromtimestamp(timestamp, tz=UTC)
        extra = _cyclic_time_values(start)
        for field in mapped:
            past = [row[field] for row in previous[-3:] if row[field] is not None]
            if past:
                extra[f"rolling_15m.{field}.mean"] = statistics.mean(past)
        previous.append(fields)
        # The window starting at the timestamp is faulty if it contains the injection or later.
        label = 0 if inject_at is None else int(timestamp + WINDOW_SECONDS > inject_at)
        features.append(SimpleNamespace(window_start=start, feature_values=extra, label=label, **fields))
    return features


def _scenario_dir(dataset_dir: str | Path, scenario: str) -> Path:
    if scenario not in SCENARIOS:
        raise ValueError("petshop_unknown_scenario")
    path = Path(dataset_dir) / scenario
    if not (path / "noissue" / "metrics.csv").is_file():
        raise ValueError("petshop_missing_noissue")
    return path


def _fault_name(target: dict) -> str:
    """The reproduction module name, e.g. issue_dynamo_db_requests, as the fault type."""

    command = str((target.get("metadata") or {}).get("reproducibility", {}).get("command", ""))
    parts = command.split()
    if "-m" in parts and parts.index("-m") + 1 < len(parts):
        return parts[parts.index("-m") + 1]
    return "unknown"


def list_issues(scenario_dir: Path) -> list[dict]:
    issues = []
    for split in SPLITS:
        folder = scenario_dir / split
        if not folder.is_dir():
            continue
        for issue in sorted(folder.iterdir()):
            if issue.name.startswith(".") or not issue.is_dir():
                continue
            target = json.loads((issue / "target.json").read_text(encoding="utf-8"))
            issues.append({
                "split": split, "name": issue.name, "path": issue / "metrics.csv",
                "root_node": target["root_cause"]["node"],
                "inject_at": float(target["target"]["timestamp"]),
                "fault": _fault_name(target),
            })
    return issues


def describe_petshop_structure(dataset_dir: str | Path, *, scenario: str) -> dict:
    """Count issues, windows and mapped fields per root node without fitting or scoring."""

    scenario_dir = _scenario_dir(dataset_dir, scenario)
    columns, normal_rows = read_metrics(scenario_dir / "noissue" / "metrics.csv")
    nodes: dict[str, dict] = {}
    for issue in list_issues(scenario_dir):
        node = issue["root_node"]
        entry = nodes.setdefault(node, {"issues": {"train": 0, "test": 0}, "normal_windows": 0, "fault_windows": 0})
        entry["issues"][issue["split"]] += 1
        issue_columns, rows = read_metrics(issue["path"])
        try:
            mapped = map_columns(issue_columns, node)
        except ValueError:
            entry["unmapped_issue_files"] = entry.get("unmapped_issue_files", 0) + 1
            continue
        windows = build_features(rows, mapped, percent=False, inject_at=issue["inject_at"])
        entry["normal_windows"] += sum(1 for row in windows if row.label == 0)
        entry["fault_windows"] += sum(1 for row in windows if row.label == 1)
    for node, entry in nodes.items():
        try:
            mapped = map_columns(columns, node)
        except ValueError:
            entry["noissue_mapped_fields"] = {}
            entry["noissue_windows"] = 0
            continue
        entry["noissue_mapped_fields"] = {field: source for field, (_, source) in mapped.items()}
        entry["noissue_windows"] = len(build_features(normal_rows, mapped, percent=False))
    return {
        "benchmark": "PetShop", "scenario": scenario,
        "noissue_rows": len(normal_rows),
        "noissue_first": normal_rows[0][0] if normal_rows else None,
        "noissue_last": normal_rows[-1][0] if normal_rows else None,
        "root_nodes": nodes,
        "note": "Structure only: no model was fitted and no window was scored.",
    }


def benchmark_petshop(
    dataset_dir: str | Path, *, scenario: str, node: str, contamination: float | None = None,
) -> dict:
    """Fit and calibrate on the no-issue period (80/20 in time), score every issue of the node."""

    if contamination is not None and not 0 < contamination < 0.5:
        raise ValueError("external_benchmark_invalid_contamination")
    fit_options = {} if contamination is None else {"contamination": contamination}
    scenario_dir = _scenario_dir(dataset_dir, scenario)
    columns, normal_rows = read_metrics(scenario_dir / "noissue" / "metrics.csv")
    mapped = map_columns(columns, node)
    percent = availability_is_percent(normal_rows, mapped)
    normal = build_features(normal_rows, mapped, percent=percent)
    cut = int(len(normal) * FIT_SHARE)
    fit_rows, calibration_rows = normal[:cut], normal[cut:]
    issues = [issue for issue in list_issues(scenario_dir) if issue["root_node"] == node]
    if not issues:
        raise ValueError("petshop_no_issues_for_node")
    pipeline, names, threshold, guards, diagnostics = fit_isolation_components(
        fit_rows, calibration_rows=calibration_rows, **fit_options,
    )
    baseline = RobustZBaseline(fit_rows, calibration_rows, **fit_options)
    # Issue labels are read only after fitting and threshold calibration.
    results = {split: [] for split in SPLITS}
    for issue in issues:
        issue_columns, rows = read_metrics(issue["path"])
        issue_mapped = map_columns(issue_columns, node)
        if set(issue_mapped) != set(mapped):
            raise ValueError("petshop_issue_field_mismatch")
        windows = build_features(rows, issue_mapped, percent=percent, inject_at=issue["inject_at"])
        model = []
        for row in windows:
            margin, _ = score_isolation_feature(
                row, pipeline=pipeline, names=names, threshold=threshold, univariate_limits=guards,
            )
            model.append(margin >= 0)
        results[issue["split"]].append(case_result(
            case=f"{issue['split']}/{issue['name']}", fault=issue["fault"],
            labels=[row.label for row in windows], model=model,
            baseline=[baseline.predict(row) for row in windows],
        ))
    every = [*results["train"], *results["test"]]

    def section(items):
        counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        for item in items:
            for key in counts:
                counts[key] += item["model"][key]
        return {
            "test_normal_windows": counts["tn"] + counts["fp"],
            "test_fault_windows": counts["tp"] + counts["fn"],
            **rates(counts),
        }

    return {
        "benchmark": "PetShop", "scenario": scenario, "node": node,
        "window_seconds": WINDOW_SECONDS,
        "contamination": DEFAULT_CONTAMINATION if contamination is None else contamination,
        "mapped_fields": {field: source for field, (_, source) in mapped.items()},
        "availability_scale": "percent" if percent else "fraction",
        "selected_features": list(names),
        "split": "no-issue period, first 80% normal fit, last 20% normal calibration; every issue of the node is tested",
        "labelling_rule": "a window is faulty if it contains target.timestamp or starts after it",
        "fit_normal_windows": len(fit_rows), "calibration_normal_windows": len(calibration_rows),
        "calibration_alert_rate": diagnostics["calibration_alert_rate"],
        "issues": {split: len(results[split]) for split in SPLITS},
        **section(every),
        **summarize(every, WINDOW_SECONDS),
        "authors_test_split": section(results["test"]),
        "authors_train_split": section(results["train"]),
    }
