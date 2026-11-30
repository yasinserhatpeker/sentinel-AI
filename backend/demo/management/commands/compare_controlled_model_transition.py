"""Read-only controlled comparison of active, rule and preregistered detectors."""

import json
from datetime import timedelta
from types import SimpleNamespace

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from demo.detection.base import DetectorMetadata
from demo.detection.comparison import compare_service_experiments
from demo.detection.isolation_forest import (
    fit_isolation_components, score_isolation_feature, split_local_training_rows,
)
from demo.detection.training_data import normal_training_features
from demo.management.commands.compare_model_feature_variants import VARIANTS
from demo.management.commands.model_data_growth import SERVICES, _parse_utc, collection_report


def controlled_comparison(*, service, training_start, training_end, start, end):
    """Fit only on pre-holdout normals; never choose a variant from holdout labels."""
    if training_end > start:
        raise ValueError("training_overlaps_comparison_window")
    gate = collection_report(service=service, start=training_start, end=training_end)
    variants = {
        name: {"status": "blocked", "reason": "clean_data_gate_closed", "selected_feature_names": None,
               "calibration_alert_count": None, "validation_alert_count": None}
        for name in VARIANTS
    }
    extra_methods = {}
    if gate["ready_for_inactive_candidate"]:
        rows = list(normal_training_features(
            environment="local", service=service, start=training_start, end=training_end,
        ))
        fit_rows, calibration_rows, validation_rows, strategy = split_local_training_rows(rows)
        if strategy != "utc_day_purged_60m" or not calibration_rows:
            for item in variants.values():
                item["reason"] = "comparison_gate_split_mismatch"
        else:
            for name, inputs in VARIANTS.items():
                try:
                    pipeline, selected, threshold, guards, diagnostics = fit_isolation_components(
                        fit_rows, calibration_rows=calibration_rows, candidate_names=inputs,
                    )
                except ValueError as error:
                    variants[name]["reason"] = str(error)
                    continue
                def score(feature, *, pipeline=pipeline, selected=selected, threshold=threshold, guards=guards):
                    margin, _ = score_isolation_feature(
                        feature, pipeline=pipeline, names=selected, threshold=threshold,
                        univariate_limits=guards,
                    )
                    return SimpleNamespace(is_anomaly=margin >= 0)

                validation_alerts = sum(score(row).is_anomaly for row in validation_rows)
                variants[name] = {
                    "status": "evaluated", "reason": None, "selected_feature_names": selected,
                    "fit_rows": len(fit_rows), "calibration_rows": len(calibration_rows),
                    "validation_rows": len(validation_rows),
                    "calibration_alert_count": diagnostics["calibration_alert_count"],
                    "calibration_alert_rate": diagnostics["calibration_alert_rate"],
                    "validation_alert_count": validation_alerts,
                    "validation_alert_rate": validation_alerts / len(validation_rows) if validation_rows else None,
                    "threshold": threshold,
                }
                role = f"variant_{name}"
                extra_methods[role] = (
                    DetectorMetadata("isolation_forest", "in_memory", f"preregistered.{name}", "not_persisted"),
                    score,
                )
    comparison = compare_service_experiments(
        service=service, start=start, end=end, extra_methods=extra_methods, bound_labels=True,
    )
    comparison.update({
        "schema_version": "controlled-detector-comparison.v1",
        "training_window": {"start": training_start.isoformat(), "end": training_end.isoformat()},
        "clean_data_gate": gate,
        "variants": variants,
        "variant_selection": "none; fit/calibration only, validation and fault labels are evaluation only",
        "activation": "none",
    })
    return comparison


class Command(BaseCommand):
    help = "Report a read-only same-window controlled transition; gated variants are fitted only in memory."

    def add_arguments(self, parser):
        parser.add_argument("--training-start", required=True)
        parser.add_argument("--training-end", required=True)
        parser.add_argument("--start", required=True, help="Inclusive prospective experiment start")
        parser.add_argument("--end", help="Exclusive prospective experiment start; defaults to now")
        parser.add_argument("--service", action="append", choices=SERVICES)

    def handle(self, *args, **options):
        training_start = _parse_utc(options["training_start"])
        training_end = _parse_utc(options["training_end"])
        start = _parse_utc(options["start"])
        end = _parse_utc(options["end"]) if options["end"] else timezone.now()
        if (training_end <= training_start or start < training_end or end <= start
                or training_end - training_start > timedelta(days=90)
                or end - start > timedelta(days=90)):
            raise CommandError("controlled_comparison_range_invalid")
        reports = [controlled_comparison(
            service=service, training_start=training_start, training_end=training_end,
            start=start, end=end,
        ) for service in (options["service"] or SERVICES)]
        self.stdout.write(json.dumps(reports, indent=2, sort_keys=True))
