"""Read-only check before fitting a new local Isolation Forest candidate."""

import json
from collections import Counter
from datetime import UTC, datetime, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sentinel.detection.isolation_forest import split_local_training_rows
from sentinel.detection.training_data import normal_training_features
from sentinel.models import TelemetryFeature




def local_services() -> list[str]:
    """Services the local (demo) project has features for; no list is kept in code."""

    return sorted(set(TelemetryFeature.objects.filter(environment="local").values_list("service", flat=True)))


def _parse_utc(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise CommandError("timestamp_must_be_iso_8601") from error
    if timezone.is_naive(parsed):
        raise CommandError("timestamp_must_be_timezone_aware")
    return parsed.astimezone(UTC)


def _days(rows) -> dict[str, int]:
    return dict(sorted(Counter(row.window_start.date().isoformat() for row in rows).items()))


def collection_report(*, service: str, start: datetime, end: datetime) -> dict:
    rows = list(normal_training_features(environment="local", service=service, start=start, end=end))
    fit_rows, calibration_rows, validation_rows, strategy = split_local_training_rows(rows)
    calibration_rows = calibration_rows or []
    complete_fit = sum(row.source_window_count == 5 for row in fit_rows)
    complete_calibration = sum(row.source_window_count == 5 for row in calibration_rows)
    complete_validation = sum(row.source_window_count == 5 for row in validation_rows)
    reasons = []
    if strategy != "utc_day_purged_60m":
        reasons.append("independent_day_split_unavailable")
    if len(fit_rows) < 100:
        reasons.append("fit_rows_below_100")
    if len(_days(fit_rows)) < 2:
        reasons.append("fit_days_below_2")
    if len(calibration_rows) < 20:
        reasons.append("calibration_rows_below_20")
    if len(validation_rows) < 40:
        reasons.append("validation_rows_below_40")
    if complete_fit < 90:
        reasons.append("complete_fit_rows_below_90")
    if complete_calibration < 20:
        reasons.append("complete_calibration_rows_below_20")
    if complete_validation < 40:
        reasons.append("complete_validation_rows_below_40")
    return {
        "service": service,
        "environment": "local",
        "start": start.isoformat(),
        "end": end.isoformat(),
        "eligible_rows_by_utc_day": _days(rows),
        "complete_source_rows": sum(row.source_window_count == 5 for row in rows),
        "eligible_row_count": len(rows),
        "split_strategy": strategy,
        "fit_rows_by_utc_day": _days(fit_rows),
        "complete_fit_rows": complete_fit,
        "calibration_rows_by_utc_day": _days(calibration_rows),
        "complete_calibration_rows": complete_calibration,
        "validation_rows_by_utc_day": _days(validation_rows),
        "complete_validation_rows": complete_validation,
        "ready_for_inactive_candidate": not reasons,
        "reasons": reasons,
    }


class Command(BaseCommand):
    help = "Report genuine normal-data growth and the inactive-candidate training gate (read-only)."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True, help="Inclusive UTC ISO-8601 timestamp")
        parser.add_argument("--end", help="Exclusive UTC ISO-8601 timestamp; defaults to now")
        parser.add_argument("--service", action="append", help="Repeat for several services; defaults to every service with features")

    def handle(self, *args, **options):
        start = _parse_utc(options["start"])
        end = _parse_utc(options["end"]) if options["end"] else timezone.now()
        if end <= start or end - start > timedelta(days=90):
            raise CommandError("model_collection_range_invalid")
        services = options["service"] or local_services()
        reports = [collection_report(service=service, start=start, end=end) for service in services]
        self.stdout.write(json.dumps(reports, indent=2, sort_keys=True))
