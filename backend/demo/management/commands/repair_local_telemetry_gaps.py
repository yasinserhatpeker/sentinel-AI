"""Bounded replay of retained real local telemetry after a scheduler gap."""

import json
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError

from demo.management.commands.model_data_growth import _parse_utc
from demo.telemetry_ingestion import completed_minute_start
from demo.telemetry_recovery import repair_report


class Command(BaseCommand):
    help = "Inspect or repair local minute and five-minute gaps from retained real events."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True)
        parser.add_argument("--end", required=True)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        start = _parse_utc(options["start"]).replace(second=0, microsecond=0)
        end = _parse_utc(options["end"]).replace(second=0, microsecond=0)
        if end <= start or end - start > timedelta(hours=24) or end > completed_minute_start():
            raise CommandError("local_telemetry_repair_range_invalid")
        self.stdout.write(json.dumps(repair_report(start=start, end=end, apply=options["apply"]), sort_keys=True))
