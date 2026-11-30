"""Compare preregistered Isolation Forest inputs without touching holdout data."""

import json
from datetime import timedelta

import numpy as np
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from demo.detection.isolation_forest import (
    MODEL_FEATURE_NAMES, feature_vector, fit_isolation_components,
    select_model_features, split_local_training_rows,
)
from demo.detection.training_data import normal_training_features
from demo.management.commands.model_data_growth import SERVICES, _parse_utc, collection_report


VARIANTS = {
    "absolute": tuple(name for name in MODEL_FEATURE_NAMES if "." not in name),
    "absolute_relative_dependency": tuple(name for name in MODEL_FEATURE_NAMES if not name.startswith("time.")),
    "current": MODEL_FEATURE_NAMES,
}


def compare_service_variants(*, service, start, end):
    gate = collection_report(service=service, start=start, end=end)
    # The splitter needs all eligible timestamps to identify the day boundaries.
    # Only fit/calibration rows enter feature selection or scoring below.
    eligible = list(normal_training_features(environment="local", service=service, start=start, end=end))
    fit_rows, calibration_rows, _validation_rows, strategy = split_local_training_rows(eligible)
    calibration_row_count = len(calibration_rows or [])
    if strategy != "utc_day_purged_60m" or not gate["ready_for_inactive_candidate"]:
        calibration_rows = []
    variants = {}
    for label, candidates in VARIANTS.items():
        try:
            selected = select_model_features(fit_rows, candidate_names=candidates) if fit_rows else ()
        except ValueError:
            selected = ()
        coverage = {
            name: sum(
                value is not None and bool(np.isfinite(float(value)))
                for row in fit_rows for value in feature_vector(row, (name,))
            )
            for name in candidates
        }
        result = {
            "selected_feature_names": selected,
            "observed_fit_rows_by_input": coverage,
            "calibration_alert_count": None,
            "calibration_alert_rate": None,
            "threshold": None,
        }
        if calibration_rows and selected:
            _, fitted_names, threshold, _, diagnostics = fit_isolation_components(
                fit_rows, calibration_rows=calibration_rows, candidate_names=candidates,
            )
            result.update({
                "selected_feature_names": fitted_names,
                "calibration_alert_count": diagnostics["calibration_alert_count"],
                "calibration_alert_rate": diagnostics["calibration_alert_rate"],
                "threshold": threshold,
            })
        variants[label] = result
    return {
        "service": service,
        "ready_for_comparison": bool(calibration_rows),
        "gate_reasons": gate["reasons"],
        "fit_rows": len(fit_rows),
        "calibration_rows": calibration_row_count,
        "fit_rows_by_utc_day": gate["fit_rows_by_utc_day"],
        "calibration_rows_by_utc_day": gate["calibration_rows_by_utc_day"],
        "variants": variants,
        "selection_scope": "fit_and_calibration_only",
    }


class Command(BaseCommand):
    help = "Preview three registered feature sets; fit in memory only after the clean-data gate opens."

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True)
        parser.add_argument("--end")
        parser.add_argument("--service", action="append", choices=SERVICES)

    def handle(self, *args, **options):
        start = _parse_utc(options["start"])
        end = _parse_utc(options["end"]) if options["end"] else timezone.now()
        if end <= start or end - start > timedelta(days=90):
            raise CommandError("model_feature_variant_range_invalid")
        reports = [
            compare_service_variants(service=service, start=start, end=end)
            for service in (options["service"] or SERVICES)
        ]
        self.stdout.write(json.dumps(reports, indent=2, sort_keys=True))
