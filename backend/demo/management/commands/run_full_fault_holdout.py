"""Run eight independent, full-window local fault experiments with real traffic."""

from __future__ import annotations

import json
import time
from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from demo.faults import ACTIVE_STATUSES, complete_expired_recoveries, start_experiment, stop_experiment
from demo.management.commands.verify_fault_experiments import SCENARIOS, timed_request
from demo.models import FaultExperiment
from demo.telemetry_ingestion import feature_window_start


def next_boundary(now):
    """Start a few seconds after a UTC five-minute boundary."""

    return feature_window_start(now) + timedelta(minutes=5, seconds=5)


class Command(BaseCommand):
    help = "Run each of the eight local fault types for six minutes on real demo traffic; never activate a model."

    def add_arguments(self, parser):
        parser.add_argument("--duration", type=int, default=360)
        parser.add_argument("--queue-jobs", type=int, default=50)
        parser.add_argument("--seed", type=int, default=9200)

    def handle(self, *args, **options):
        duration = options["duration"]
        queue_jobs = options["queue_jobs"]
        seed = options["seed"]
        if not 300 <= duration <= 600:
            raise CommandError("duration must be between 300 and 600 seconds")
        if not 20 <= queue_jobs <= 50:
            raise CommandError("queue-jobs must be between 20 and 50")
        if not 0 <= seed <= 2_147_483_639:
            raise CommandError("seed_out_of_range")

        actor = get_user_model().objects.filter(is_active=True, is_superuser=True).order_by("pk").first()
        if actor is None:
            raise CommandError("an active super-admin is required")
        complete_expired_recoveries()
        if FaultExperiment.objects.filter(environment="local", status__in=ACTIVE_STATUSES).exists():
            raise CommandError("active_or_recovering_fault_experiment")

        self.stdout.write(json.dumps({"event": "holdout_started", "scenario_count": len(SCENARIOS), "duration_seconds": duration}), ending="\n")
        for index, scenario in enumerate(SCENARIOS, start=1):
            # Keep all fault/recovery intervals separate, including across services.
            while True:
                complete_expired_recoveries()
                recovering = FaultExperiment.objects.filter(
                    environment="local", status=FaultExperiment.Status.RECOVERING,
                ).order_by("recovery_until").first()
                if recovering is None:
                    break
                time.sleep(min(10, max(0.2, (recovering.recovery_until - timezone.now()).total_seconds())))

            start_at = next_boundary(timezone.now())
            while timezone.now() < start_at:
                time.sleep(min(10, (start_at - timezone.now()).total_seconds()))

            experiment = start_experiment(
                actor=actor, service=scenario["service"], fault_type=scenario["fault_type"],
                duration_seconds=duration, parameters=scenario["parameters"], seed=seed + index,
            )
            if experiment.status != FaultExperiment.Status.ACTIVE:
                raise CommandError(f"fault_start_failed:{scenario['name']}:{experiment.failure_reason}")
            self.stdout.write(json.dumps({
                "event": "fault_started", "index": index, "type": scenario["name"],
                "service": scenario["service"], "experiment_id": str(experiment.pk),
                "started_at": experiment.started_at.isoformat(),
            }), ending="\n")
            self.stdout.flush()

            try:
                if scenario["fault_type"] in (FaultExperiment.FaultType.QUEUE_BACKLOG, FaultExperiment.FaultType.TASK_FAILURE):
                    self._enqueue_reports(scenario, queue_jobs)
                deadline = time.monotonic() + duration - 5
                second_batch_at = time.monotonic() + duration / 2
                second_batch_sent = False
                while time.monotonic() < deadline:
                    if not second_batch_sent and time.monotonic() >= second_batch_at:
                        if scenario["fault_type"] in (FaultExperiment.FaultType.QUEUE_BACKLOG, FaultExperiment.FaultType.TASK_FAILURE):
                            self._enqueue_reports(scenario, queue_jobs)
                        second_batch_sent = True
                    time.sleep(min(5, max(0.1, deadline - time.monotonic())))
            finally:
                stopped = stop_experiment(experiment)
            self.stdout.write(json.dumps({
                "event": "fault_stopped", "index": index, "type": scenario["name"],
                "experiment_id": str(experiment.pk), "status": stopped.status,
                "stopped_at": stopped.stopped_at.isoformat(),
                "fault_labels": stopped.ground_truth_windows.filter(label="fault_active").count(),
            }), ending="\n")
            self.stdout.flush()

        self.stdout.write(json.dumps({"event": "holdout_completed", "scenario_count": len(SCENARIOS)}), ending="\n")

    def _enqueue_reports(self, scenario, count):
        for _ in range(count):
            result = timed_request(
                scenario["url"], data={"report_type": f"holdout-{uuid4().hex[:16]}"},
            )
            if result["status"] != 201:
                raise CommandError(f"report_enqueue_failed:{result['status']}")
