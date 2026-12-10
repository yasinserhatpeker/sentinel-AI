"""Offline PetShop anomaly benchmark; does not touch application data."""

import json

from django.core.management.base import BaseCommand, CommandError

from sentinel.detection.benchmarks.petshop import SCENARIOS, benchmark_petshop, describe_petshop_structure


class Command(BaseCommand):
    help = "Evaluate Isolation Forest on the public PetShop dataset (read-only)."

    def add_arguments(self, parser):
        parser.add_argument("dataset", help="Path to the PetShop dataset folder")
        parser.add_argument("--scenario", required=True, choices=SCENARIOS)
        parser.add_argument("--node", help="Root-cause node; required unless --structure-only")
        parser.add_argument("--contamination", type=float, help="Isolation Forest contamination (default 0.05)")
        parser.add_argument("--structure-only", action="store_true", help="Count issues, windows and fields without fitting or scoring")

    def handle(self, *args, **options):
        try:
            if options["structure_only"]:
                report = describe_petshop_structure(options["dataset"], scenario=options["scenario"])
            elif not options["node"]:
                raise CommandError("--node is required unless --structure-only is given")
            else:
                report = benchmark_petshop(
                    options["dataset"], scenario=options["scenario"], node=options["node"],
                    contamination=options["contamination"],
                )
        except (OSError, ValueError, KeyError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
