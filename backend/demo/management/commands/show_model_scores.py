"""Show measured detector precision, recall and F1 in a developer terminal."""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from demo.detection.comparison import compare_service_experiments
from demo.management.commands.model_data_growth import SERVICES, _parse_utc
from demo.models import DetectorModel

ROLES = (
    ("active_isolation_forest", "Isolation Forest (active)"),
    ("candidate_isolation_forest", "Isolation Forest (candidate)"),
    ("static_threshold", "Static threshold"),
    ("median_mad", "Median/MAD"),
)


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _score(value: float | None) -> str:
    return "—" if value is None else f"{value:.3f}"


class Command(BaseCommand):
    help = (
        "Show same-window precision, recall and F1 for the active model, an optional trained "
        "candidate and the baselines on completed local faults."
    )

    def add_arguments(self, parser):
        parser.add_argument("--service", action="append", choices=SERVICES, help="Repeat to select services; defaults to all")
        parser.add_argument("--start", help="Inclusive UTC ISO-8601 experiment start; defaults to seven days ago")
        parser.add_argument("--end", help="Exclusive UTC ISO-8601 experiment start; defaults to now")
        parser.add_argument("--features", action="store_true", help="List each model's training range and input features")
        parser.add_argument(
            "--candidate", action="append", metavar="MODEL_VERSION",
            help="Score a trained, not yet active model next to the active one; repeat for several services",
        )

    def handle(self, *args, **options):
        end = _parse_utc(options["end"]) if options["end"] else timezone.now()
        start = _parse_utc(options["start"]) if options["start"] else end - timedelta(days=7)
        if end <= start or end - start > timedelta(days=90):
            raise CommandError("comparison_range_invalid")
        candidates = self._candidates(options["candidate"] or [])
        services = options["service"] or (sorted(candidates) if candidates else SERVICES)

        self.stdout.write(f"Local fault evaluation | {start.isoformat()} to {end.isoformat()}")
        self.stdout.write("Scores use complete, common five-minute windows from completed experiments.\n")
        totals: dict[str, dict[str, int]] = {}
        for service in services:
            report = compare_service_experiments(service=service, start=start, end=end, candidate=candidates.get(service))
            support = report["experiment_support"]
            self.stdout.write(
                f"{service} | completed={support['completed_in_range']} "
                f"eligible={support['eligible_experiments']} "
                f"fault_experiments={support['experiments_with_common_fault_windows']} "
                f"common_windows={support['common_decision_windows']}"
            )
            if options["features"]:
                self._describe_models(service, report, candidates.get(service))
            for role, title in ROLES:
                result = report["methods"].get(role)
                if result is None:
                    if role == "active_isolation_forest":
                        self.stdout.write("  Isolation Forest: no active model")
                    continue
                version = result["identity"].get("model_version") or "—"
                if result["fault_windows"] == 0:
                    self.stdout.write(f"  {role} ({version}): F1=— Recall=— | no eligible fault windows")
                    continue
                self.stdout.write(
                    f"  {role} ({version}): Precision={_score(result.get('precision'))} "
                    f"F1={result['f1_score']:.3f} "
                    f"Recall={result['recall']:.3f} "
                    f"TP={result['true_positive']} FN={result['false_negative']} "
                    f"FP={result['false_positive']} normal={result['normal_windows']} "
                    f"FPR={_score(result.get('false_positive_rate'))}"
                )
                pooled = totals.setdefault(role, {"tp": 0, "fn": 0, "fp": 0, "normal": 0})
                pooled["tp"] += result["true_positive"]
                pooled["fn"] += result["false_negative"]
                pooled["fp"] += result["false_positive"]
                pooled["normal"] += result["normal_windows"]
            self.stdout.write("")
        if len(services) > 1 and totals:
            self._write_totals(totals)

    def _candidates(self, versions: list[str]) -> dict[str, DetectorModel]:
        candidates: dict[str, DetectorModel] = {}
        for version in versions:
            model = DetectorModel.objects.filter(
                model_version=version, environment="local", detector_type="isolation_forest",
                status=DetectorModel.Status.TRAINED,
            ).first()
            if model is None:
                raise CommandError(f"candidate_not_found_or_not_trained:{version}")
            if model.service in candidates:
                raise CommandError(f"candidate_service_duplicate:{model.service}")
            candidates[model.service] = model
        return candidates

    def _describe_models(self, service: str, report: dict, candidate: DetectorModel | None) -> None:
        models = [("active", DetectorModel.objects.filter(
            model_version=report.get("active_model_version"),
        ).first() if report.get("active_model_version") else None), ("candidate", candidate)]
        for label, model in models:
            if model is None:
                continue
            config = model.configuration or {}
            self.stdout.write(
                f"  {label} model {model.model_version} | detector {model.detector_version} | "
                f"{model.feature_schema_version} | trained {model.trained_from:%Y-%m-%d %H:%M} to "
                f"{model.trained_until:%Y-%m-%d %H:%M} UTC | {model.sample_count} windows | "
                f"contamination {config.get('contamination')} | {config.get('n_estimators')} trees"
            )
            self.stdout.write(f"    features ({len(model.feature_names)}): {', '.join(model.feature_names)}")
            guards = sorted((config.get("univariate_upper_limits") or {}).keys())
            if guards:
                self.stdout.write(f"    guards ({len(guards)}): {', '.join(guards)}")

    def _write_totals(self, totals: dict[str, dict[str, int]]) -> None:
        self.stdout.write("All selected services, pooled windows")
        for role, _title in ROLES:
            pooled = totals.get(role)
            if pooled is None:
                continue
            tp, fn, fp, normal = pooled["tp"], pooled["fn"], pooled["fp"], pooled["normal"]
            self.stdout.write(
                f"  {role}: Precision={_score(_ratio(tp, tp + fp))} "
                f"F1={_score(_ratio(2 * tp, 2 * tp + fp + fn))} "
                f"Recall={_score(_ratio(tp, tp + fn))} "
                f"TP={tp} FN={fn} FP={fp} normal={normal} FPR={_score(_ratio(fp, normal))}"
            )
