"""Print a read-only same-window fault detector comparison."""

import json
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sentinel.detection.comparison import compare_service_experiments
from sentinel.management.commands.model_data_growth import SERVICES, _parse_utc
from sentinel.models import DetectorModel


class Command(BaseCommand):
    help = "Compare persisted active/rule decisions and optional in-memory candidate scores on identical local fault windows."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True, help="Inclusive UTC ISO-8601 experiment start")
        parser.add_argument("--end", help="Exclusive UTC ISO-8601 experiment start; defaults to now")
        parser.add_argument("--service", action="append", choices=SERVICES, help="Repeat for several services; defaults to all")
        parser.add_argument("--candidate-version", help="Exact trained candidate version; requires one --service")

    def handle(self, *args, **options):
        start = _parse_utc(options["start"])
        end = _parse_utc(options["end"]) if options["end"] else timezone.now()
        if end <= start or end - start > timedelta(days=90):
            raise CommandError("comparison_range_invalid")
        services = options["service"] or SERVICES
        candidate = None
        if options["candidate_version"]:
            if len(services) != 1:
                raise CommandError("candidate_requires_one_service")
            candidate = DetectorModel.objects.filter(
                environment="local", service=services[0], detector_type="isolation_forest",
                model_version=options["candidate_version"], status=DetectorModel.Status.TRAINED,
            ).first()
            if candidate is None:
                raise CommandError("trained_candidate_not_found_for_service")
        reports = [compare_service_experiments(service=service, start=start, end=end, candidate=candidate) for service in services]
        self.stdout.write(json.dumps(reports, indent=2, sort_keys=True))
