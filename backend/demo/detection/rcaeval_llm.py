"""Turn public RCAEval cases into the product's incident context, read-only.

Each case becomes one incident: one-minute medians per service, the case's own
pre-injection minutes as the normal baseline, and the first ten minutes after injection
as the incident. The deviation rules, aliases, prompt and schema are the product's, so the
score measures the same analysis an operator would see.
"""

from __future__ import annotations

import csv
import io
import math
import random
import statistics
import zipfile
from collections import defaultdict
from types import SimpleNamespace

from demo.incident_analysis import METRIC_FIELDS, metric_deviations

from .rcaeval_benchmark import _list_cases, _safe_number, _subset_config

CONTEXT_VERSION = "rcaeval-incident-context.v1"
MINUTE_SECONDS = 60
MIN_SAMPLES_PER_MINUTE = 10
BASELINE_MIN_MINUTES = 10
INCIDENT_MINUTES = 10
MAX_DECISIONS = 20
MINUTES_PER_SERVICE = 3
MAX_CASES = 60
# Column suffixes per product field; memory is bytes and latency seconds in the archives.
SUFFIXES = {
    "request_count": ("workload", "load"),
    "cpu_average": ("cpu",),
    "memory_average_mb": ("mem",),
    "latency_p95_ms": ("latency-90", "latency"),
}
SCALE = {"memory_average_mb": 1 / (1024 * 1024), "latency_p95_ms": 1000.0}


def case_label(name: str) -> tuple[str, str]:
    """(root service, fault) from <subset>/<root>_<fault>/<repeat>/<file>."""

    root, _separator, fault = name.split("/")[1].rpartition("_")
    return root, fault


def _columns(fieldnames: list[str]) -> dict[str, dict[str, str]]:
    services: dict[str, dict[str, str]] = defaultdict(dict)
    present = set(fieldnames)
    for column in fieldnames:
        service, separator, suffix = column.rpartition("_")
        if not separator or not service:
            continue
        for field, suffixes in SUFFIXES.items():
            if suffix in suffixes and field not in services[service]:
                # Prefer the first listed suffix (latency-90 over latency) when both exist.
                services[service][field] = next(f"{service}_{item}" for item in suffixes if f"{service}_{item}" in present)
    return {service: fields for service, fields in services.items() if len(fields) >= 3}


def case_minutes(archive: zipfile.ZipFile, name: str, max_bytes: int) -> dict[str, dict[int, SimpleNamespace]]:
    """Per service, one feature-like row per minute relative to injection (minute 0 = injection)."""

    inject_at = int(archive.read(name.rsplit("/", 1)[0] + "/inject_time.txt").decode("ascii").strip())
    if archive.getinfo(name).file_size > max_bytes:
        raise ValueError("external_case_too_large")
    samples: dict[tuple[str, int, str], list[float]] = defaultdict(list)
    with archive.open(name) as source:
        reader = csv.DictReader(io.TextIOWrapper(source, encoding="utf-8"))
        if not reader.fieldnames or "time" not in reader.fieldnames:
            raise ValueError("external_case_missing_time")
        columns = _columns(list(reader.fieldnames))
        for item in reader:
            timestamp = _safe_number(item["time"])
            if timestamp is None:
                continue
            minute = math.floor((timestamp - inject_at) / MINUTE_SECONDS)
            if minute >= INCIDENT_MINUTES:
                continue
            for service, fields in columns.items():
                for field, column in fields.items():
                    value = _safe_number(item.get(column))
                    if value is not None:
                        samples[(service, minute, field)].append(value * SCALE.get(field, 1.0))
    rows: dict[str, dict[int, SimpleNamespace]] = defaultdict(dict)
    for (service, minute, field), values in samples.items():
        if len(values) < MIN_SAMPLES_PER_MINUTE:
            continue
        row = rows[service].setdefault(minute, SimpleNamespace(**{name: None for name in METRIC_FIELDS}))
        setattr(row, field, float(statistics.median(values)))
    return rows


def case_context(minutes: dict[str, dict[int, SimpleNamespace]]) -> dict | None:
    """The product's incident context for one case, or None when no service clearly changed."""

    candidates = []
    for service, by_minute in minutes.items():
        baseline = [row for minute, row in by_minute.items() if minute < 0]
        if len(baseline) < BASELINE_MIN_MINUTES:
            continue
        flagged = []
        for minute in range(INCIDENT_MINUTES):
            row = by_minute.get(minute)
            if row is None:
                continue
            deviations = metric_deviations(row, baseline, min_windows=BASELINE_MIN_MINUTES)
            if deviations and all(item["normal"] is not None for item in deviations):
                flagged.append((minute, row, deviations))
        # The first change and the strongest ones; the product caps an incident at 20 decisions.
        if flagged:
            strongest = sorted(flagged[1:], key=lambda item: -max(abs(dev["score"]) for dev in item[2]))
            candidates.extend((service, *item) for item in [flagged[0], *strongest[: MINUTES_PER_SERVICE - 1]])
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[1], item[0]))
    services = sorted({item[0] for item in candidates})
    # Every member keeps its first minute even when the cap cuts later ones.
    firsts = {}
    for item in candidates:
        firsts.setdefault(item[0], item)
    chosen = list(firsts.values())
    chosen += [item for item in candidates if item not in chosen][: max(0, MAX_DECISIONS - len(chosen))]
    chosen.sort(key=lambda item: (item[1], item[0]))
    decisions = []
    for index, (service, minute, row, deviations) in enumerate(chosen, 1):
        decisions.append({
            "evidence_id": f"decision:{index}", "service": service, "severity": "warning",
            "detector_type": "external_benchmark", "minutes_from_start": minute, "deviations": deviations,
            "metrics": {field: round(value, 3) for field in METRIC_FIELDS if (value := getattr(row, field)) is not None},
        })
    onset = {service: item[1] for service, item in firsts.items()}
    return {
        "schema_version": CONTEXT_VERSION, "services": services, "decisions": decisions,
        "technical_evidence": [], "deployment_references": [], "deployments": [], "calls": [],
        "membership_count": len(decisions),
        "onset_minutes": dict(sorted(onset.items(), key=lambda item: (item[1], item[0]))),
        "availability": {"metrics": True, "logs": False, "traces": False, "deployments": False},
        "evidence_ids": [row["evidence_id"] for row in decisions],
    }


def rule_root(context: dict) -> str:
    """No-LLM baseline: among the earliest services, the one whose metric rose most against its normal."""

    first = min(context["onset_minutes"].values())
    earliest = [service for service, minute in context["onset_minutes"].items() if minute == first]

    def strength(service):
        rows = [dev for row in context["decisions"] if row["service"] == service for dev in row["deviations"]]
        return (max((dev["change"] or 0) for dev in rows), max(abs(dev["score"] or 0) for dev in rows))

    return max(sorted(earliest), key=strength)


def sample_cases(archive: zipfile.ZipFile, subset: str, limit: int, seed: int) -> list[str]:
    """A seeded sample spread evenly over (root service, fault) groups."""

    if not 1 <= limit <= MAX_CASES:
        raise ValueError("external_benchmark_limit_out_of_range")
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for name, _root, _repeat in _list_cases(archive, subset):
        groups[case_label(name)].append(name)
    generator = random.Random(seed)
    queues = []
    for key in sorted(groups):
        names = sorted(groups[key])
        generator.shuffle(names)
        queues.append(names)
    generator.shuffle(queues)
    picked = []
    while len(picked) < limit and any(queues):
        for queue in queues:
            if queue and len(picked) < limit:
                picked.append(queue.pop())
    return picked


def subset_max_bytes(subset: str) -> int:
    return _subset_config(subset)["max_bytes"]
