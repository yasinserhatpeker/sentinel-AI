"""Execute the frozen 29 November round-2 local fault matrix sequentially."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import time

from run_candidate_fault_holdout import django, next_window_start, queue_jobs, until


RESULT_PATH = Path(__file__).resolve().parents[1] / "docs" / "candidate-fault-holdout-round2-2026-11-29.jsonl"
WORKLOAD_CONTAINER = "c390d9e2f2e33c1beda196f6806e034152dd094dc834aa9c5f0b391d0289d252"
NOT_BEFORE = datetime(2026, 11, 29, 17, 43, 5, tzinfo=timezone.utc)
SCENARIOS = (
    ("reporting-worker", "queue_backlog", {"delay_ms": 5000}, 8501),
    ("orders-api", "high_latency", {"delay_ms": 250}, 8502),
    ("payments-api", "error_burst", {"error_probability": 0.20}, 8503),
    ("inventory-api", "error_burst", {"error_probability": 0.20}, 8504),
    ("notifications-api", "database_slowdown", {"delay_ms": 250}, 8505),
    ("reporting-worker", "high_latency", {"delay_ms": 300}, 8506),
    ("orders-api", "database_slowdown", {"delay_ms": 250}, 8507),
    ("payments-api", "database_slowdown", {"delay_ms": 250}, 8508),
    ("inventory-api", "high_latency", {"delay_ms": 300}, 8509),
    ("notifications-api", "error_burst", {"error_probability": 0.20}, 8510),
    ("reporting-worker", "error_burst", {"error_probability": 0.20}, 8511),
    ("orders-api", "high_latency", {"delay_ms": 150}, 8512),
    ("payments-api", "error_burst", {"error_probability": 0.10}, 8513),
    ("inventory-api", "high_latency", {"delay_ms": 150}, 8514),
    ("notifications-api", "error_burst", {"error_probability": 0.10}, 8515),
    ("reporting-worker", "database_slowdown", {"delay_ms": 250}, 8516),
)
FROZEN_MODELS = {
    "orders-api": ("if-206759ef7a36418f9513ad066dca18dc", "if-754f3ad70e22401ca5412c5fb6b1c83e"),
    "payments-api": ("if-548a2032f8b545149340a20a12e9f801", "if-be513f76eae2458292b5e67524b1aa94"),
    "inventory-api": ("if-4b42e7d0c03b40c3ba6229b47c0a3531", "if-6d9df843fae246178949968b63bf2974"),
    "notifications-api": ("if-205a64d4919c4f01940caeccb1e0117f", "if-61e4a837d37a48c0aeec6f46d2dd11bd"),
    "reporting-worker": ("if-67cb57adbfa142dda59c39adfa21831d", "if-5447f3d2351f40258fe49618029d81e4"),
}


def record(event: str, **fields) -> None:
    line = json.dumps({"at": datetime.now(timezone.utc).isoformat(), "event": event, **fields}, sort_keys=True)
    with RESULT_PATH.open("a", encoding="utf-8") as stream:
        stream.write(line + "\n")
    print(line, flush=True)


def workload_running() -> bool:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", WORKLOAD_CONTAINER],
        capture_output=True, text=True, timeout=15, check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def preflight() -> None:
    if not workload_running():
        raise RuntimeError("bounded_workload_not_running")
    state = django(
        "import json; from demo.models import FaultExperiment,DetectorModel; "
        "from demo.faults import complete_expired_recoveries; complete_expired_recoveries(); "
        "print('HOLDOUT_JSON:'+json.dumps({'faults':list(FaultExperiment.objects.filter(status__in=['pending','active','recovering']).values_list('service','status')),'models':list(DetectorModel.objects.filter(environment='local',detector_type='isolation_forest',status__in=['active','trained']).values_list('service','model_version','status','feature_schema_version'))}))"
    )
    if state["faults"]:
        raise RuntimeError(f"unsettled_faults: {state['faults']}")
    models = {(service, version): (status, schema) for service, version, status, schema in state["models"]}
    for service, (active, candidate) in FROZEN_MODELS.items():
        if models.get((service, active), (None,))[0] != "active":
            raise RuntimeError(f"active_model_changed: {service}")
        expected = "features.v3" if service == "reporting-worker" else "features.v2"
        if models.get((service, candidate)) != ("trained", expected):
            raise RuntimeError(f"candidate_model_changed: {service}")


def verify_clean_controls() -> None:
    result = django(
        "import json; from datetime import datetime,timezone; from demo.models import TelemetryFeature; "
        "start=datetime(2026,11,29,16,55,tzinfo=timezone.utc); "
        "end=datetime(2026,11,29,17,40,tzinfo=timezone.utc); "
        "services=['orders-api','payments-api','inventory-api','notifications-api','reporting-worker']; "
        "counts={s:TelemetryFeature.objects.filter(schema_version=('features.v3' if s=='reporting-worker' else 'features.v2'),environment='local',service=s,source_window_count=5,window_start__gte=start,window_start__lt=end).count() for s in services}; "
        "print('HOLDOUT_JSON:'+json.dumps(counts))"
    )
    record("clean_control_support", counts=result)
    if any(count < 8 for count in result.values()):
        raise RuntimeError(f"clean_controls_below_8: {result}")


def run_scenario(service: str, fault_type: str, parameters: dict, seed: int) -> None:
    preflight()
    target = next_window_start(datetime.now(timezone.utc))
    record("waiting_for_window", service=service, target=target.isoformat())
    until(target)
    if not workload_running():
        raise RuntimeError("bounded_workload_stopped_before_fault")
    payload = json.dumps({"service": service, "fault_type": fault_type, "parameters": parameters, "seed": seed})
    code = (
        "import json; from django.contrib.auth import get_user_model; from demo.faults import start_experiment; "
        f"p=json.loads({payload!r}); "
        "a=get_user_model().objects.filter(is_active=True,is_superuser=True).order_by('pk').first(); "
        "assert a is not None; "
        "e=start_experiment(actor=a,service=p['service'],fault_type=p['fault_type'],duration_seconds=360,parameters=p['parameters'],seed=p['seed']); "
        "print('HOLDOUT_JSON:'+json.dumps({'id':str(e.pk),'status':e.status,'started_at':e.started_at.isoformat() if e.started_at else None,'expires_at':e.expires_at.isoformat() if e.expires_at else None,'failure_reason':e.failure_reason}))"
    )
    started = django(code)
    record("fault_started", service=service, fault_type=fault_type, seed=seed, **started)
    if started["status"] != "active":
        raise RuntimeError(f"fault_failed_to_start: {started}")
    if fault_type == "queue_backlog":
        record("queue_batch", service=service, batch=1, **queue_jobs(seed, 1, 50))
        until(datetime.fromisoformat(started["started_at"]) + timedelta(minutes=3))
        record("queue_batch", service=service, batch=2, **queue_jobs(seed, 2, 50))
    until(datetime.fromisoformat(started["expires_at"]) + timedelta(seconds=5))
    code = (
        "import json; from demo.models import FaultExperiment; from demo.faults import stop_experiment; "
        f"e=stop_experiment(FaultExperiment.objects.get(pk={started['id']!r})); "
        "print('HOLDOUT_JSON:'+json.dumps({'status':e.status,'stopped_at':e.stopped_at.isoformat() if e.stopped_at else None,'recovery_until':e.recovery_until.isoformat() if e.recovery_until else None,'labels':e.ground_truth_windows.count()}))"
    )
    stopped = django(code)
    record("fault_stopped", service=service, experiment_id=started["id"], **stopped)
    recovery = datetime.fromisoformat(stopped["recovery_until"]) if stopped["recovery_until"] else datetime.now(timezone.utc)
    until(recovery + timedelta(seconds=5))


def main() -> None:
    preflight()
    record("campaign_started", scenario_count=len(SCENARIOS), not_before=NOT_BEFORE.isoformat())
    until(NOT_BEFORE)
    verify_clean_controls()
    for index, (service, fault_type, parameters, seed) in enumerate(SCENARIOS, 1):
        run_scenario(service, fault_type, parameters, seed)
        record("scenario_completed", number=index, service=service, fault_type=fault_type)
    record("campaign_completed")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        record("campaign_failed", error=str(exc))
        raise
