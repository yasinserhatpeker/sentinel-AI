"""Create incident history from existing anomaly decisions, without rescoring."""

from datetime import datetime, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from demo.incidents import correlate_window
from demo.models import DetectionDecision


class Command(BaseCommand):
    help = "Correlate existing local anomaly decisions in a bounded UTC interval. Safe to rerun."

    def add_arguments(self, parser):
        parser.add_argument("--environment", choices=("local",), required=True)
        parser.add_argument("--start", required=True)
        parser.add_argument("--end", required=True)

    def handle(self, *args, **options):
        try:
            start = datetime.fromisoformat(options["start"].replace("Z", "+00:00"))
            end = datetime.fromisoformat(options["end"].replace("Z", "+00:00"))
        except ValueError as error:
            raise CommandError("incident_range_invalid") from error
        if timezone.is_naive(start) or timezone.is_naive(end) or end <= start or end - start > timedelta(days=30):
            raise CommandError("incident_range_invalid")
        windows = DetectionDecision.objects.filter(
            environment=options["environment"], is_anomaly=True,
            feature__window_start__gte=start, feature__window_start__lt=end,
        ).order_by("feature__window_start").values_list("feature__window_start", flat=True).distinct()
        count = sum(correlate_window(window, environment=options["environment"]) for window in windows)
        self.stdout.write(self.style.SUCCESS(f"incident_decisions_linked={count}"))
