"""Show measured detector F1 and recall in a developer terminal."""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from demo.detection.comparison import compare_service_experiments
from demo.management.commands.model_data_growth import SERVICES, _parse_utc


class Command(BaseCommand):
    help = "Show same-window F1/recall for the active model and baselines on completed local faults."

    def add_arguments(self, parser):
        parser.add_argument("--service", action="append", choices=SERVICES, help="Repeat to select services; defaults to all")
        parser.add_argument("--start", help="Inclusive UTC ISO-8601 experiment start; defaults to seven days ago")
        parser.add_argument("--end", help="Exclusive UTC ISO-8601 experiment start; defaults to now")

    def handle(self, *args, **options):
        end = _parse_utc(options["end"]) if options["end"] else timezone.now()
        start = _parse_utc(options["start"]) if options["start"] else end - timedelta(days=7)
        if end <= start or end - start > timedelta(days=90):
            raise CommandError("comparison_range_invalid")

        self.stdout.write(f"Local fault evaluation | {start.isoformat()} to {end.isoformat()}")
        self.stdout.write("Scores use complete, common five-minute windows from completed experiments.\n")
        for service in options["service"] or SERVICES:
            report = compare_service_experiments(service=service, start=start, end=end)
            support = report["experiment_support"]
            self.stdout.write(
                f"{service} | completed={support['completed_in_range']} "
                f"eligible={support['eligible_experiments']} "
                f"fault_experiments={support['experiments_with_common_fault_windows']} "
                f"common_windows={support['common_decision_windows']}"
            )
            for role in ("active_isolation_forest", "static_threshold", "median_mad"):
                result = report["methods"].get(role)
                if result is None:
                    if role == "active_isolation_forest":
                        self.stdout.write("  Isolation Forest: no active model")
                    continue
                version = result["identity"].get("model_version") or "—"
                if result["fault_windows"] == 0:
                    self.stdout.write(f"  {role} ({version}): F1=— Recall=— | no eligible fault windows")
                    continue
                self.stdout.write(
                    f"  {role} ({version}): F1={result['f1_score']:.3f} "
                    f"Recall={result['recall']:.3f} "
                    f"TP={result['true_positive']} FN={result['false_negative']} "
                    f"FP={result['false_positive']} normal={result['normal_windows']}"
                )
            self.stdout.write("")
