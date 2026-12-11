"""Rebuild the final evaluation tables from stored local results and RCAEval engine scores.

Read-only: nothing is written to the database and no external service is called. Every live
run is a UTC range holding one holdout; RCAEval inputs are the JSON files written by
``benchmark_rcaeval_engine --json``. The output is ``results.md`` and ``results.json``.
"""

import json
import math
from collections import Counter
from pathlib import Path
from statistics import median

from django.core.management.base import BaseCommand, CommandError

from sentinel.detection.comparison import compare_service_experiments
from sentinel.management.commands.model_data_growth import _parse_utc, local_services
from sentinel.management.commands.show_analysis_accuracy import FAULT_TYPES, score_experiments, unmatched_incidents
from sentinel.models import DetectorModel, FaultExperiment

REPORT_VERSION = "final-evaluation-report.v1"
DETECTION_ROLES = ("active_isolation_forest", "candidate_isolation_forest", "static_threshold", "median_mad")
ROLE_LABELS = {
    "active_isolation_forest": "Isolation Forest (active)", "candidate_isolation_forest": "Isolation Forest (candidate)",
    "static_threshold": "Static threshold", "median_mad": "Median/MAD",
}
RCAEVAL_METHODS = {
    "engine": "Sentinel rule", "earliest_only": "Earliest only", "largest_change_only": "Largest change only",
    "robust_score_only": "Robust score only", "random_expected": "Random (expected)",
}
Z95 = 1.959963984540054


def wilson(successes: int, total: int) -> tuple[float, float] | None:
    """Wilson 95% interval for a rate; None without observations."""

    if total <= 0:
        return None
    p = successes / total
    denominator = 1 + Z95 ** 2 / total
    centre = (p + Z95 ** 2 / (2 * total)) / denominator
    half = Z95 * math.sqrt(p * (1 - p) / total + Z95 ** 2 / (4 * total ** 2)) / denominator
    return (max(0.0, centre - half), min(1.0, centre + half))


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def parse_run(value: str):
    try:
        start, end = (_parse_utc(part) for part in value.split(","))
    except ValueError as error:
        raise CommandError("run must be START,END in ISO 8601 UTC") from error
    if start >= end:
        raise CommandError("run start must be before its end")
    return start, end


def detection_counts(start, end, candidates: dict) -> dict:
    """Pooled window counts per method over every service for one run."""

    totals = {role: Counter() for role in DETECTION_ROLES}
    delays = {role: [] for role in DETECTION_ROLES}
    for service in local_services():
        report = compare_service_experiments(service=service, start=start, end=end, candidate=candidates.get(service))
        for role, result in report["methods"].items():
            if role not in totals or not result:
                continue
            totals[role].update({
                "tp": result["true_positive"], "fn": result["false_negative"],
                "fp": result["false_positive"], "normal": result["normal_windows"],
            })
            if result.get("median_detection_delay_seconds") is not None:
                delays[role].append(result["median_detection_delay_seconds"])
    return {role: {**counts, "delays": delays[role]} for role, counts in totals.items() if counts["tp"] + counts["fn"] or counts["normal"]}


def detection_row(counts: dict) -> dict:
    tp, fn, fp, normal = (counts.get(key, 0) for key in ("tp", "fn", "fp", "normal"))
    precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
    return {
        "tp": tp, "fn": fn, "fp": fp, "normal_windows": normal,
        "precision": precision, "recall": recall, "recall_ci": wilson(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        # Labelled normal windows that alarmed; a window can be normal without being a false positive
        # for every method, so the rate uses that method's own normal windows.
        "false_alert_rate": _ratio(fp, normal), "false_alert_ci": wilson(fp, normal),
        "median_delay_seconds": median(counts["delays"]) if counts.get("delays") else None,
    }


def incident_counts(start, end) -> dict:
    experiments = FaultExperiment.objects.filter(
        environment="local", status=FaultExperiment.Status.COMPLETED, started_at__gte=start, started_at__lt=end,
    ).order_by("started_at")
    scored = score_experiments(experiments)
    total = Counter()
    for row in scored["rows"].values():
        total.update(row)
    return {
        "faults": total["runs"], "incident": total["incident"], "own": total["own"], "root": total["root"],
        "finding": total["finding"], "finding_scored": total["finding_scored"],
        "by_fault": {fault: dict(scored["rows"][fault]) for fault in FAULT_TYPES if scored["rows"][fault]["runs"]},
        "false_incidents": unmatched_incidents(start, end, scored["matched_incidents"]),
        "hours": (end - start).total_seconds() / 3600,
    }


def incident_row(counts: dict) -> dict:
    faults = counts["faults"]
    return {
        "faults": faults,
        **{key: {"count": counts[key], "of": faults, "rate": _ratio(counts[key], faults), "ci": wilson(counts[key], faults)}
           for key in ("incident", "own", "root")},
        "finding": {"count": counts["finding"], "of": counts["finding_scored"], "rate": _ratio(counts["finding"], counts["finding_scored"]),
                    "ci": wilson(counts["finding"], counts["finding_scored"])},
        "false_incidents": counts["false_incidents"], "hours": round(counts["hours"], 2),
        "false_incidents_per_hour": _ratio(counts["false_incidents"], counts["hours"]),
    }


def pool(rows: list[dict], keys) -> dict:
    total = Counter()
    for row in rows:
        total.update({key: row.get(key, 0) for key in keys})
    return dict(total)


def _pct(value) -> str:
    return "–" if value is None else f"{value * 100:.1f}"


def _ci(interval) -> str:
    return "–" if not interval else f"{interval[0] * 100:.1f}–{interval[1] * 100:.1f}"


def _fraction(cell: dict) -> str:
    return f"{cell['count']}/{cell['of']} ({_pct(cell['rate'])}%, {_ci(cell['ci'])})"


def render_markdown(result: dict) -> str:
    lines = [
        "# Final evaluation results", "",
        f"Generated by `final_evaluation_report` ({REPORT_VERSION}) under protocol commit `{result['protocol_commit']}`.",
        "Rates are percentages with 95% intervals (Wilson for live counts, bootstrap over cases for RCAEval).",
        "Read these figures together with [the limits](limits.md); external LLM figures are only in [the history note](llm-history.md).", "",
    ]
    if result["live"]["runs"]:
        lines += ["## Live holdouts", "", "| Run (UTC) | Faults |", "|---|---:|"]
        lines += [f"| {run['start']} – {run['end']} | {run['incidents']['faults']} |" for run in result["live"]["runs"]]
        lines += ["", "### Detection, pooled over runs (five-minute windows)", "",
                  "| Method | Precision | Recall (95% CI) | F1 | False-alert rate (95% CI) | TP | FN | FP / normal | Median delay (s) |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for role, row in result["live"]["detection"].items():
            delay = "–" if row["median_delay_seconds"] is None else f"{row['median_delay_seconds']:.0f}"
            lines.append(
                f"| {ROLE_LABELS[role]} | {_pct(row['precision'])} | {_pct(row['recall'])} ({_ci(row['recall_ci'])}) | {_pct(row['f1'])} | "
                f"{_pct(row['false_alert_rate'])} ({_ci(row['false_alert_ci'])}) | {row['tp']} | {row['fn']} | {row['fp']} / {row['normal_windows']} | {delay} |"
            )
        incidents = result["live"]["incidents"]
        per_hour = incidents["false_incidents_per_hour"]
        per_hour = "–" if per_hour is None else f"{per_hour:.2f}"
        lines += ["", "### Incidents and root cause, pooled over runs", "",
                  "| Measure | Count (rate, 95% CI) |", "|---|---|",
                  f"| Faults with an incident | {_fraction(incidents['incident'])} |",
                  f"| Faults with their own incident | {_fraction(incidents['own'])} |",
                  f"| Incident root service correct | {_fraction(incidents['root'])} |",
                  f"| Finding root service correct (own incidents) | {_fraction(incidents['finding'])} |",
                  f"| Incidents without a fault | {incidents['false_incidents']} in {incidents['hours']} h "
                  f"({per_hour} per hour) |"]
    if result["rcaeval"]:
        lines += ["", "## Root cause on public RCAEval cases (every case, no sampling)", ""]
        for subset in result["rcaeval"]:
            seen = " — partly seen during development, reported apart" if subset["seen"] else ""
            lines += [f"### {subset['subset']} ({subset['summary']['cases']} cases){seen}", "",
                      "| Method | AC@1 (95% CI) | AC@3 (95% CI) | AC@5 | Avg@5 |", "|---|---:|---:|---:|---:|"]
            for method, label in RCAEVAL_METHODS.items():
                row = subset["summary"]["methods"].get(method)
                if row is None:
                    continue
                lines.append(
                    f"| {label} | {_pct(row['ac@1'])} ({_ci(row.get('ac@1_ci'))}) | {_pct(row['ac@3'])} ({_ci(row.get('ac@3_ci'))}) | "
                    f"{_pct(row['ac@5'])} | {_pct(row.get('avg@5'))} |"
                )
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


class Command(BaseCommand):
    help = "Rebuild the final evaluation tables (Markdown and JSON) from stored holdouts and RCAEval engine scores. Read-only."

    def add_arguments(self, parser):
        parser.add_argument("--protocol-commit", required=True, help="Commit of docs/evaluation/protocol.md the runs were made under")
        parser.add_argument("--run", action="append", default=[], help="One holdout as START,END in ISO 8601 UTC; repeat per run")
        parser.add_argument("--rcaeval", action="append", default=[], help="A benchmark_rcaeval_engine --json file; repeat per archive")
        parser.add_argument("--seen-subset", action="append", default=["RE2-SS"], help="RCAEval subsets that informed the rule")
        parser.add_argument("--candidate", action="append", default=[], help="Candidate model version to score next to the active one")
        parser.add_argument("--out", required=True, help="Directory for results.md and results.json")

    def handle(self, *args, **options):
        if not options["run"] and not options["rcaeval"]:
            raise CommandError("give at least one --run or --rcaeval")
        runs = [parse_run(value) for value in options["run"]]
        candidates = {model.service: model for model in DetectorModel.objects.filter(
            environment="local", detector_type="isolation_forest", model_version__in=options["candidate"])}
        if len(candidates) != len(set(options["candidate"])):
            raise CommandError("candidate model not found")
        live_runs, detection_runs, incident_runs = [], [], []
        for start, end in runs:
            detection = detection_counts(start, end, candidates)
            incidents = incident_counts(start, end)
            detection_runs.append(detection)
            incident_runs.append(incidents)
            live_runs.append({
                "start": f"{start:%Y-%m-%d %H:%M}", "end": f"{end:%Y-%m-%d %H:%M}",
                "detection": {role: detection_row(counts) for role, counts in detection.items()},
                "incidents": incident_row(incidents),
            })
        pooled_detection = {}
        for role in DETECTION_ROLES:
            rows = [run[role] for run in detection_runs if role in run]
            if rows:
                pooled_detection[role] = detection_row({**pool(rows, ("tp", "fn", "fp", "normal")),
                                                        "delays": [delay for row in rows for delay in row["delays"]]})
        pooled_incidents = incident_row(pool(incident_runs, ("faults", "incident", "own", "root", "finding", "finding_scored",
                                                             "false_incidents", "hours"))) if incident_runs else None
        rcaeval = []
        for path in options["rcaeval"]:
            try:
                data = json.loads(Path(path).read_text())
            except (OSError, ValueError) as error:
                raise CommandError(f"rcaeval file unreadable: {path}") from error
            rcaeval.append({"subset": data["subset"], "engine_version": data["engine_version"],
                            "seen": data["subset"] in options["seen_subset"], "summary": data["summary"]})
        rcaeval.sort(key=lambda item: (item["seen"], item["subset"]))
        result = {
            "report_version": REPORT_VERSION, "protocol_commit": options["protocol_commit"],
            "live": {"runs": live_runs, "detection": pooled_detection, "incidents": pooled_incidents},
            "rcaeval": rcaeval,
        }
        out = Path(options["out"])
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n")
        (out / "results.md").write_text(render_markdown(result))
        self.stdout.write(f"Wrote {out / 'results.md'} and {out / 'results.json'}")
