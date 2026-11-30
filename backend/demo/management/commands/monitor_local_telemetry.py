"""Read-only freshness check for complete real-source feature windows."""

import json
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Max
from django.utils import timezone

from demo.management.commands.model_data_growth import SERVICES
from demo.models import TelemetryEvent, TelemetryFeature
from demo.telemetry_ingestion import FEATURE_SCHEMA_V2


def freshness_report(*, now, max_age_minutes=15):
    cutoff = now - timedelta(minutes=max_age_minutes)
    result = []
    for service in SERVICES:
        latest_raw = TelemetryEvent.objects.filter(
            environment="local", service=service,
        ).aggregate(value=Max("observed_at"))["value"]
        latest_complete = TelemetryFeature.objects.filter(
            schema_version=FEATURE_SCHEMA_V2, environment="local", service=service,
            source_window_count=5,
        ).aggregate(value=Max("window_start"))["value"]
        latest_complete_end = latest_complete + timedelta(minutes=5) if latest_complete else None
        if latest_raw is None or latest_raw < cutoff:
            status = "no_recent_raw_traffic"
        elif latest_complete_end is None or latest_complete_end < cutoff:
            status = "complete_feature_lag"
        else:
            status = "healthy"
        result.append({
            "service": service,
            "status": status,
            "latest_raw_at": latest_raw.isoformat() if latest_raw else None,
            "latest_complete_feature_end": latest_complete_end.isoformat() if latest_complete_end else None,
        })
    return {
        "environment": "local", "checked_at": now.isoformat(),
        "max_age_minutes": max_age_minutes,
        "services": result,
    }


class Command(BaseCommand):
    help = "Report delayed complete-source features separately from absent raw traffic."

    def add_arguments(self, parser):
        parser.add_argument("--max-age-minutes", type=int, default=15)
        parser.add_argument("--fail-on-lag", action="store_true")

    def handle(self, *args, **options):
        max_age = options["max_age_minutes"]
        if max_age < 10 or max_age > 120:
            raise CommandError("telemetry_freshness_age_invalid")
        report = freshness_report(now=timezone.now(), max_age_minutes=max_age)
        self.stdout.write(json.dumps(report, sort_keys=True))
        if options["fail_on_lag"] and any(
            row["status"] != "healthy" for row in report["services"]
        ):
            raise CommandError("local_telemetry_stale")
