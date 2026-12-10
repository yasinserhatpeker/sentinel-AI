"""Offline RCAEval anomaly benchmark; does not touch application data."""

import json
import zipfile

from django.core.management.base import BaseCommand, CommandError

from sentinel.detection.benchmarks.rcaeval import SUBSETS, benchmark_rcaeval, describe_rcaeval_structure


class Command(BaseCommand):
    help = "Evaluate Isolation Forest on disjoint RCAEval repetitions (read-only)."

    def add_arguments(self, parser):
        parser.add_argument("archive", help="Path to a public RCAEval archive, for example RE1-SS.zip")
        parser.add_argument("--service", required=True, help="Root-cause service in the benchmark")
        parser.add_argument("--subset", default="RE1-OB", choices=sorted(SUBSETS), help="Archive subset (default RE1-OB)")
        parser.add_argument("--rotate", action="store_true", help="Leave one repetition out, test every repetition once")
        parser.add_argument("--contamination", type=float, help="Isolation Forest contamination (default 0.05)")
        parser.add_argument("--structure-only", action="store_true", help="Count cases, windows and fields without fitting or scoring")

    def handle(self, *args, **options):
        try:
            if options["structure_only"]:
                report = describe_rcaeval_structure(
                    options["archive"], service=options["service"], subset=options["subset"],
                )
            else:
                report = benchmark_rcaeval(
                    options["archive"], service=options["service"],
                    subset=options["subset"], rotate=options["rotate"],
                    contamination=options["contamination"],
                )
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
