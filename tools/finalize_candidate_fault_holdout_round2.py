"""Write a read-only comparison after the frozen local fault campaign finishes."""

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time

from run_candidate_fault_holdout_round2 import FROZEN_MODELS, RESULT_PATH


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_JSON = ROOT / "docs" / "candidate-fault-holdout-round2-2026-11-29-results.json"
OUTPUT_MD = ROOT / "docs" / "candidate-fault-holdout-round2-2026-11-29-results.md"
COMPOSE_DIR = Path("/Users/yasinpeker/Desktop/sentinel-ai")


def campaign_state() -> str | None:
    if not RESULT_PATH.exists():
        return None
    events = [json.loads(line) for line in RESULT_PATH.read_text().splitlines() if line.strip()]
    terminal = [event["event"] for event in events if event["event"] in ("campaign_completed", "campaign_failed")]
    return terminal[-1] if terminal else None


def collect() -> dict:
    models = {service: candidate for service, (_active, candidate) in FROZEN_MODELS.items()}
    code = """
import json
from datetime import datetime, timezone
from demo.detection.comparison import compare_service_experiments
from demo.detection.promotion import promotion_review
from demo.models import DetectorModel, FaultExperiment, TelemetryFeature
models = json.loads(MODELS_JSON)
start = datetime(2026, 11, 29, 0, 0, tzinfo=timezone.utc)
end = datetime.now(timezone.utc)
out = {}
for service, version in models.items():
    candidate = DetectorModel.objects.get(environment='local', service=service, model_version=version)
    report = compare_service_experiments(service=service, start=start, end=end, candidate=candidate, bound_labels=True)
    review = promotion_review(candidate)
    out[service] = {
        'active_model_version': report['active_model_version'],
        'candidate_model_version': report['candidate_model_version'],
        'candidate_schema': candidate.feature_schema_version,
        'eligible': review['eligible'], 'reasons': review['reasons'],
        'support': report['experiment_support'], 'clean_controls': report['clean_controls'],
        'methods': {role: {key: value for key, value in result.items() if key != 'identity'} for role, result in report['methods'].items()},
        'experiments': report['experiments'],
    }
queue = FaultExperiment.objects.filter(environment='local', service='reporting-worker', fault_type='queue_backlog', seed=8501).order_by('-created_at').first()
if queue and queue.started_at:
    rows = TelemetryFeature.objects.filter(environment='local', service='reporting-worker', schema_version='features.v3', window_start__gte=queue.started_at.replace(second=0, microsecond=0) - __import__('datetime').timedelta(minutes=5), window_start__lt=queue.expires_at).order_by('window_start')
    out['reporting-worker']['queue_feature_evidence'] = [{'window_start': row.window_start.isoformat(), 'sources': row.source_window_count, 'depth_max': row.queue_depth_max, 'oldest_age_max_seconds': row.queue_oldest_age_max_seconds} for row in rows]
print('HOLDOUT_JSON:' + json.dumps({'generated_at': end.isoformat(), 'services': out}))
"""
    # The model map is a local constant, never external input.
    code = "MODELS_JSON = " + repr(json.dumps(models)) + "\n" + code
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "api", "python", "manage.py", "shell", "-c", code],
        cwd=COMPOSE_DIR, capture_output=True, text=True, timeout=180, check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-1200:])
    lines = [line.removeprefix("HOLDOUT_JSON:") for line in result.stdout.splitlines() if line.startswith("HOLDOUT_JSON:")]
    if len(lines) != 1:
        raise RuntimeError(result.stdout[-1200:])
    return json.loads(lines[0])


def write_report(report: dict) -> None:
    OUTPUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    lines = ["# Prospective local fault holdout, round 2", "", f"Generated {report['generated_at']}. No model was activated by this report.", "",
             "| Service | Complete fault experiments | Kinds | Clean windows | Active clean alerts | Candidate clean alerts | Active missed | Candidate missed | Promotion review |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for service, data in report["services"].items():
        support = data["support"]
        kinds = {row["fault_type"] for row in data["experiments"] if row["common_fault_windows"]}
        controls = data["clean_controls"]
        active = data["methods"].get("active_isolation_forest", {})
        candidate = data["methods"]["candidate_isolation_forest"]
        verdict = "eligible for review" if data["eligible"] else ", ".join(data["reasons"])
        lines.append(f"| {service} | {support['experiments_with_common_fault_windows']} | {len(kinds)} | {controls['common_windows']} | {controls['active_alerts']} | {controls['candidate_alerts']} | {active.get('missed_experiments', '—')} | {candidate['missed_experiments']} | {verdict} |")
    lines += ["", "A fault counted only when a complete five-minute primary window overlapped the injection for at least 240 seconds and the injected metric measurably changed. Clean controls are local workload windows outside recorded fault and recovery periods plus a 60-minute history guard. They are not externally labelled. See the JSON report for every method's window counts, false alarms, detection delay, and per-experiment result.", ""]
    queue = report["services"]["reporting-worker"].get("queue_feature_evidence", [])
    if queue:
        lines += ["## Queue feature evidence", "", "| Window UTC | Source minutes | Maximum queue depth | Maximum oldest age (s) |", "|---|---:|---:|---:|"]
        for row in queue:
            lines.append(f"| {row['window_start']} | {row['sources']} | {row['depth_max']} | {row['oldest_age_max_seconds']} |")
        lines.append("")
    OUTPUT_MD.write_text("\n".join(lines))


def main() -> None:
    deadline = time.monotonic() + 5 * 3600
    while time.monotonic() < deadline:
        state = campaign_state()
        if state == "campaign_completed":
            report = collect()
            write_report(report)
            print(f"completed: {OUTPUT_MD}", flush=True)
            return
        if state == "campaign_failed":
            raise RuntimeError("fault campaign failed; inspect the JSONL log")
        time.sleep(30)
    raise TimeoutError("fault campaign did not complete within five hours")


if __name__ == "__main__":
    main()
