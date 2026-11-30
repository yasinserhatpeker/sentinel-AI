"""Offline RE1-OB anomaly benchmark; does not touch application data."""

import json
import zipfile

from django.core.management.base import BaseCommand, CommandError

from demo.detection.rcaeval_benchmark import benchmark_re1_ob


class Command(BaseCommand):
    help = "Evaluate Isolation Forest on disjoint RCAEval RE1-OB runs (read-only)."

    def add_arguments(self, parser):
        parser.add_argument("archive", help="Path to the public RE1-OB.zip archive")
        parser.add_argument("--service", required=True, help="Root-cause service in the benchmark")

    def handle(self, *args, **options):
        try:
            report = benchmark_re1_ob(options["archive"], service=options["service"])
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
