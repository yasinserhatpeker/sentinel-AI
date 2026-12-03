"""Create corrected v3 queue features from retained local minute aggregates."""

import json
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError

from demo.management.commands.model_data_growth import _parse_utc
from demo.models import TelemetryFeature
from demo.telemetry_ingestion import FEATURE_SCHEMA_V2, materialize_corrected_queue_window


class Command(BaseCommand):
    help = "Backfill local features.v3 without changing features.v2 or historical decisions."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True)
        parser.add_argument("--end", required=True)

    def handle(self, *args, **options):
        start, end = _parse_utc(options["start"]), _parse_utc(options["end"])
        if end <= start or end - start > timedelta(days=90):
            raise CommandError("queue_feature_backfill_range_invalid")
        windows = list(TelemetryFeature.objects.filter(
            schema_version=FEATURE_SCHEMA_V2, environment="local",
            window_start__gte=start, window_start__lt=end,
        ).order_by("window_start").values_list("window_start", flat=True).distinct())
        created_or_refreshed = sum(
            materialize_corrected_queue_window(window, environment="local", only_if_more_sources=True)
            for window in windows
        )
        self.stdout.write(json.dumps({
            "schema_version": "queue-feature-backfill.v1",
            "windows": len(windows), "created_or_refreshed": created_or_refreshed,
        }))
