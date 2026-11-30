"""Run the frozen 29 November local fault holdout against the live demo stack.

The workload is started separately. This script only starts bounded demo faults,
records their IDs, and waits for each real recovery before continuing.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import time


COMPOSE_DIR = Path("/Users/yasinpeker/Desktop/sentinel-ai")
RESULT_PATH = Path(__file__).resolve().parents[1] / "docs" / "candidate-fault-holdout-2026-11-29.jsonl"
SCENARIOS = (
    ("orders-api", "error_burst", {"error_probability": 0.15}, 8401),
    ("notifications-api", "high_latency", {"delay_ms": 300}, 8402),
    ("inventory-api", "database_slowdown", {"delay_ms": 250}, 8403),
    ("payments-api", "high_latency", {"delay_ms": 350}, 8404),
    ("reporting-worker", "queue_backlog", {"delay_ms": 2000}, 8405),
)
MODEL_VERSIONS = {
    "orders-api": ("if-206759ef7a36418f9513ad066dca18dc", "if-754f3ad70e22401ca5412c5fb6b1c83e"),
    "notifications-api": ("if-205a64d4919c4f01940caeccb1e0117f", "if-61e4a837d37a48c0aeec6f46d2dd11bd"),
    "inventory-api": ("if-4b42e7d0c03b40c3ba6229b47c0a3531", "if-6d9df843fae246178949968b63bf2974"),
    "payments-api": ("if-548a2032f8b545149340a20a12e9f801", "if-be513f76eae2458292b5e67524b1aa94"),
    "reporting-worker": ("if-67cb57adbfa142dda59c39adfa21831d", "if-2c047e20d56d4b80bb92811da719a5ea"),
}


def record(event: str, **fields: object) -> None:
    item = {"at": datetime.now(timezone.utc).isoformat(), "event": event, **fields}
    line = json.dumps(item, ensure_ascii=False, sort_keys=True)
    with RESULT_PATH.open("a", encoding="utf-8") as output:
        output.write(line + "\n")
    print(line, flush=True)


def django(code: str) -> dict:
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "api", "python", "manage.py", "shell", "-c", code],
        cwd=COMPOSE_DIR, text=True, capture_output=True, timeout=30, check=False,
    )
    if result.returncode:
        raise RuntimeError(f"Django command failed: {result.stderr[-800:]}")
    lines = [line.removeprefix("HOLDOUT_JSON:") for line in result.stdout.splitlines() if line.startswith("HOLDOUT_JSON:")]
    if len(lines) != 1:
        raise RuntimeError(f"Expected one structured Django result, got {result.stdout[-800:]}")
    return json.loads(lines[0])


def until(target: datetime) -> None:
    while True:
        left = (target - datetime.now(timezone.utc)).total_seconds()
        if left <= 0:
            return
        time.sleep(min(left, 10))


def next_window_start(now: datetime) -> datetime:
    minute = (now.minute // 5 + 1) * 5
    rounded = now.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=minute)
    return rounded + timedelta(seconds=5)


def queue_jobs(seed: int, batch: int, count: int = 30) -> dict:
    code = (
        "import json,urllib.request; from uuid import uuid4; "
        "statuses=[]; "
        f"\nfor n in range({count}):\n"
        f" body=json.dumps({{'report_type':'holdout-{seed}-{batch}-'+str(n)+'-'+uuid4().hex[:8]}}).encode();"
        " req=urllib.request.Request('http://reporting-worker:8080/v1/reports/',data=body,headers={'Content-Type':'application/json'},method='POST');"
        "\n with urllib.request.urlopen(req,timeout=10) as response: statuses.append(response.status)\n"
        "print('HOLDOUT_JSON:'+json.dumps({'sent':len(statuses),'statuses':sorted(set(statuses))}))"
    )
    return django(code)


def main() -> None:
    preflight = django(
        "import json; from demo.models import FaultExperiment,DetectorModel; "
        "print('HOLDOUT_JSON:'+json.dumps({'faults':list(FaultExperiment.objects.filter(status__in=['pending','active','recovering']).values_list('service','fault_type','status')),'models':list(DetectorModel.objects.filter(environment='local',detector_type='isolation_forest',status__in=['active','trained']).values_list('service','model_version','status'))}))"
    )
    if preflight["faults"]:
        raise RuntimeError(f"Other faults already active: {preflight['faults']}")
    models = {(service, version): status for service, version, status in preflight["models"]}
    for service, (active, candidate) in MODEL_VERSIONS.items():
        if models.get((service, active)) != "active" or models.get((service, candidate)) != "trained":
            raise RuntimeError(f"Frozen models changed for {service}")
    record("preflight_passed", model_versions=MODEL_VERSIONS)
    record("warming_up", until=(datetime.now(timezone.utc) + timedelta(minutes=11)).isoformat())
    until(datetime.now(timezone.utc) + timedelta(minutes=11))

    for service, fault_type, parameters, seed in SCENARIOS:
        target = next_window_start(datetime.now(timezone.utc))
        record("waiting_for_window", service=service, target=target.isoformat())
        until(target)
        payload = json.dumps({"service": service, "fault_type": fault_type, "parameters": parameters, "seed": seed})
        code = (
            "import json; from django.contrib.auth import get_user_model; "
            "from demo.faults import start_experiment; "
            f"p=json.loads({payload!r}); "
            "a=get_user_model().objects.filter(is_active=True,is_superuser=True).order_by('pk').first(); "
            "assert a is not None; "
            "e=start_experiment(actor=a,service=p['service'],fault_type=p['fault_type'],duration_seconds=360,parameters=p['parameters'],seed=p['seed']); "
            "print('HOLDOUT_JSON:'+json.dumps({'id':str(e.pk),'status':e.status,'started_at':e.started_at.isoformat() if e.started_at else None,'expires_at':e.expires_at.isoformat() if e.expires_at else None,'failure_reason':e.failure_reason}))"
        )
        started = django(code)
        record("fault_started", service=service, fault_type=fault_type, seed=seed, **started)
        if started["status"] != "active":
            raise RuntimeError(f"Fault did not activate: {service}: {started}")
        if fault_type == "queue_backlog":
            record("queue_batch", service=service, batch=1, **queue_jobs(seed, 1))
            until(datetime.fromisoformat(started["started_at"]) + timedelta(minutes=3))
            record("queue_batch", service=service, batch=2, **queue_jobs(seed, 2))
        until(datetime.fromisoformat(started["expires_at"]) + timedelta(seconds=5))
        stop_code = (
            "import json; from demo.models import FaultExperiment; from demo.faults import stop_experiment; "
            f"e=stop_experiment(FaultExperiment.objects.get(pk={started['id']!r})); "
            "print('HOLDOUT_JSON:'+json.dumps({'status':e.status,'stopped_at':e.stopped_at.isoformat() if e.stopped_at else None,'recovery_until':e.recovery_until.isoformat() if e.recovery_until else None,'labels':e.ground_truth_windows.count()}))"
        )
        stopped = django(stop_code)
        record("fault_stopped", service=service, experiment_id=started["id"], **stopped)
        recovery = datetime.fromisoformat(stopped["recovery_until"]) if stopped["recovery_until"] else datetime.now(timezone.utc)
        until(recovery + timedelta(seconds=5))
    record("campaign_completed")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        record("campaign_failed", error=str(exc))
        raise
