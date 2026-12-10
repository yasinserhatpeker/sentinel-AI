"""Show measured detector precision, recall and F1 in a developer terminal."""

import textwrap
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sentinel.detection.comparison import compare_service_experiments
from sentinel.management.commands.model_data_growth import SERVICES, _parse_utc
from sentinel.models import DetectorModel

from ._report_text import LANGUAGES, count, metric, rate, score, span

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


def _percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


VIEW_TEXT = {
    "tr": {
        "training_title": "EĞİTİM VERİSİ  ·  aktif Isolation Forest modelleri",
        "training_intro": (
            "Her model yalnızca normal davranışı öğrenir. Eğitim, kalibrasyon ve doğrulama ayrı UTC günleridir (arada 60 dk).",
            "Ayrı tutulan normal günlerdeki alarm oranı, modelin yanlış alarm oranıdır.",
        ),
        "training_columns": ("Servis", "Model", "Sürüm", "Eğitim pen.", "Girdi", "Kalibrasyon alarmı", "Doğrulama alarmı"),
        "all_services": "Tüm servisler",
        "no_model": "aktif model yok",
        "facts_title": "Eğitim ayarları",
        "facts": ("Aralık", "Ağaç", "Contamination", "Bölme"),
        "range": "{start} – {end} UTC",
        "inputs": "Servis başına girdiler",
        "guards": "Tek metrikli sınırlar",
        "summary_title": "CANLI ARIZA TESTİ  ·  {start} – {end} UTC",
        "summary_intro": "Her yöntem aynı beş dakikalık pencerelerde puanlandı; yalnızca tamamlanmış deneyler.",
        "per_service": "Servis başına F1 (yakalanan / arıza penceresi)",
        "service": "Servis",
        "faults": "Arıza",
        "roles": {"active_isolation_forest": "Isolation Forest", "candidate_isolation_forest": "IF adayı",
                  "static_threshold": "Sabit eşik", "median_mad": "Median/MAD"},
        "empty": ("Puanlanacak arıza penceresi yok. Bir model yalnızca etkinleştirildikten sonra başlayan deneylerle "
                  "puanlanır; bir arıza testi çalıştırıp onun zaman aralığını kullanın."),
        "used_title": "Kullanılan veri",
        "used": (("Servis", "{services} servis"), ("Deney", "{experiments} arıza deneyi"),
                 ("Pencere", "{windows} beş dakikalık test penceresi ({faults} arıza, {normal} normal)"),
                 ("Eğitim", "{trained} normal pencere, pencere başına {metrics} metrik")),
        "pooled_title": "Tüm servislerin toplamı",
        "pooled_columns": ("Yöntem", "Precision", "Recall", "F1", "Yakalanan", "Kaçan", "Yanlış alarm"),
        "no_windows": "uygun arıza penceresi yok",
    },
    "en": {
        "training_title": "TRAINING DATA  ·  active Isolation Forest models",
        "training_intro": (
            "Each model learns normal behaviour only. Fit, calibration and validation use separate UTC days (60-min gap).",
            "The alert rate on the held-out normal days is the model's false-alert rate.",
        ),
        "training_columns": ("Service", "Model", "Detector", "Fit windows", "Inputs", "Calibration alerts", "Validation alerts"),
        "all_services": "All services",
        "no_model": "no active model",
        "facts_title": "Training settings",
        "facts": ("Range", "Trees", "Contamination", "Split"),
        "range": "{start} to {end} UTC",
        "inputs": "Inputs per service",
        "guards": "Single-metric guards",
        "summary_title": "LIVE FAULT TEST  ·  {start} to {end} UTC",
        "summary_intro": "Same five-minute windows for every method, completed experiments only.",
        "per_service": "F1 per service (caught / fault windows)",
        "service": "Service",
        "faults": "Faults",
        "roles": {"active_isolation_forest": "Isolation Forest", "candidate_isolation_forest": "IF candidate",
                  "static_threshold": "Static threshold", "median_mad": "Median/MAD"},
        "empty": ("No fault windows to score. A model is scored only on experiments that started after it was "
                  "activated; run a fault test and use its time range."),
        "used_title": "Data used",
        "used": (("Services", "{services} services"), ("Experiments", "{experiments} fault experiments"),
                 ("Windows", "{windows} five-minute test windows ({faults} fault, {normal} normal)"),
                 ("Training", "{trained} normal windows, {metrics} metrics per window")),
        "pooled_title": "All services pooled",
        "pooled_columns": ("Method", "Precision", "Recall", "F1", "Caught", "Missed", "False alerts"),
        "no_windows": "no eligible fault windows",
    },
}
RULE = "=" * 92


def _wrapped(label: str, items: list[str], label_width: int = 0, width: int = 92) -> list[str]:
    """A comma-separated list under an aligned label; an item never splits across lines."""
    first = f"  {label:<{label_width}}  " if label else "  "
    joined = ", ".join(item.replace(" ", "\u00a0") for item in items)
    lines = textwrap.wrap(joined, width=width, initial_indent=first, subsequent_indent=" " * len(first),
                          break_on_hyphens=False, break_long_words=False)
    return [line.replace("\u00a0", " ") for line in lines]


SUMMARY_ROLES = ("active_isolation_forest", "candidate_isolation_forest", "static_threshold", "median_mad")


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
        parser.add_argument("--training", action="store_true", help="Readable table of the active models' training data and false-alert rates; scores nothing")
        parser.add_argument("--summary", action="store_true", help="Readable table: one row per service, pooled totals per method")
        parser.add_argument("--lang", choices=LANGUAGES, default="tr", help="Language of --training and --summary (default tr)")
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
        if options["training"]:
            self._write_training(services, options["lang"])
            return
        if options["summary"]:
            self._write_summary(services, start, end, candidates, options["lang"])
            return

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

    def _active_models(self, services: list[str]) -> dict[str, DetectorModel]:
        return {
            model.service: model
            for model in DetectorModel.objects.filter(
                environment="local", detector_type="isolation_forest",
                status=DetectorModel.Status.ACTIVE, service__in=services,
            )
        }

    def _banner(self, title: str, lines=()) -> None:
        self.stdout.write(RULE)
        self.stdout.write(f" {title}")
        for line in lines:
            self.stdout.write(f" {line}")
        self.stdout.write(RULE + "\n")

    def _facts(self, title: str, rows) -> None:
        width = max(len(label) for label, _value in rows)
        self.stdout.write(title)
        for label, value in rows:
            self.stdout.write(f"  {label:<{width}} : {value}")

    def _write_training(self, services: list[str], lang: str) -> None:
        text = VIEW_TEXT[lang]
        models = self._active_models(services)
        self._banner(text["training_title"], text["training_intro"])
        columns = text["training_columns"]
        header = (
            f"  {columns[0]:<18} {columns[1]:<12} {columns[2]:<6} {columns[3]:>11} {columns[4]:>6}  "
            f"{columns[5]:>18}  {columns[6]:>16}"
        )
        line = "  " + "-" * (len(header) - 2)
        self.stdout.write(header)
        self.stdout.write(line)
        totals = {"calibration": [0, 0], "validation": [0, 0]}
        for service in services:
            model = models.get(service)
            if model is None:
                self.stdout.write(f"  {service:<18} {text['no_model']}")
                continue
            diagnostics = (model.configuration or {}).get("training_diagnostics") or {}
            row = {}
            for part in ("calibration", "validation"):
                hits, total = diagnostics.get(f"{part}_alert_count"), diagnostics.get(f"{part}_sample_count")
                row[part] = rate(hits, total, lang)
                if hits is not None and total:
                    totals[part][0] += hits
                    totals[part][1] += total
            fit = diagnostics.get("fit_sample_count")
            self.stdout.write(
                f"  {service:<18} {model.model_version[:11]:<12} {model.detector_version:<6} "
                f"{count(fit, lang) if fit is not None else '—':>11} {len(model.feature_names):>6}  "
                f"{row['calibration']:>18}  {row['validation']:>16}"
            )
        self.stdout.write(line)
        self.stdout.write(
            f"  {text['all_services']:<18} {'':<12} {'':<6} {'':>11} {'':>6}  "
            f"{rate(*totals['calibration'], lang):>18}  {rate(*totals['validation'], lang):>16}"
        )
        first = next(iter(models.values()), None)
        if first is not None:
            config = first.configuration or {}
            contamination = config.get("contamination")
            diagnostics = config.get("training_diagnostics") or {}
            labels = text["facts"]
            self.stdout.write("")
            self._facts(text["facts_title"], [
                (labels[0], text["range"].format(start=f"{first.trained_from:%Y-%m-%d %H:%M}",
                                                 end=f"{first.trained_until:%Y-%m-%d %H:%M}")),
                (labels[1], config.get("n_estimators")),
                (labels[2], score(contamination, lang).rstrip("0") if isinstance(contamination, float) else contamination),
                (labels[3], diagnostics.get("split_strategy") or "—"),
            ])
        self.stdout.write("\n" + text["inputs"])
        label_width = max((len(f"{service} ({len(model.feature_names)})") for service, model in models.items()), default=0)
        for service in services:
            model = models.get(service)
            if model is None:
                continue
            for wrapped in _wrapped(f"{service} ({len(model.feature_names)})",
                                    [metric(name, lang) for name in model.feature_names], label_width):
                self.stdout.write(wrapped)
        guards = sorted({name for model in models.values() for name in ((model.configuration or {}).get("univariate_upper_limits") or {})})
        if guards:
            self.stdout.write("")
            self.stdout.write(text["guards"])
            for wrapped in _wrapped("", [metric(name, lang) for name in guards]):
                self.stdout.write(wrapped)

    def _write_summary(self, services, start, end, candidates, lang: str) -> None:
        text = VIEW_TEXT[lang]
        self._banner(text["summary_title"].format(start=f"{start:%Y-%m-%d %H:%M}", end=f"{end:%Y-%m-%d %H:%M}"),
                     (text["summary_intro"],))
        roles = [role for role in SUMMARY_ROLES if role != "candidate_isolation_forest" or candidates]
        models = self._active_models(services)
        used = {"experiments": 0, "fault": 0, "normal": 0}
        header = f"  {text['service']:<18} {text['faults']:>6}  " + "  ".join(f"{text['roles'][role]:>16}" for role in roles)
        self.stdout.write(text["per_service"])
        self.stdout.write(header)
        self.stdout.write("  " + "-" * (len(header) - 2))
        totals = {role: {"tp": 0, "fn": 0, "fp": 0, "normal": 0} for role in roles}
        for service in services:
            report = compare_service_experiments(service=service, start=start, end=end, candidate=candidates.get(service))
            methods = report["methods"]
            faults = next((result["fault_windows"] for result in methods.values() if result), 0)
            used["experiments"] += report["experiment_support"]["experiments_with_common_fault_windows"]
            used["fault"] += faults
            used["normal"] += next((result["normal_windows"] for result in methods.values() if result), 0)
            cells = []
            for role in roles:
                result = methods.get(role)
                if not result or result["fault_windows"] == 0:
                    cells.append(f"{'—':>16}")
                    continue
                cells.append(f"{score(result['f1_score'], lang)} ({result['true_positive']}/{result['fault_windows']})".rjust(16))
                pooled = totals[role]
                pooled["tp"] += result["true_positive"]
                pooled["fn"] += result["false_negative"]
                pooled["fp"] += result["false_positive"]
                pooled["normal"] += result["normal_windows"]
            self.stdout.write(f"  {service:<18} {faults:>6}  " + "  ".join(cells))
        self.stdout.write("")
        if all(pooled["tp"] + pooled["fn"] == 0 for pooled in totals.values()):
            self.stdout.write(text["empty"])
            return
        trained = sum(((model.configuration or {}).get("training_diagnostics") or {}).get("fit_sample_count") or 0 for model in models.values())
        values = dict(
            services=len(services), experiments=used["experiments"],
            windows=count(used["fault"] + used["normal"], lang), faults=used["fault"], normal=used["normal"],
            trained=count(trained, lang), metrics=span([len(model.feature_names) for model in models.values()]),
        )
        self._facts(text["used_title"], [(label, value.format(**values)) for label, value in text["used"]])
        self.stdout.write("\n" + text["pooled_title"])
        columns = text["pooled_columns"]
        header = (
            f"  {columns[0]:<18} {columns[1]:>9} {columns[2]:>7} {columns[3]:>6} {columns[4]:>10} "
            f"{columns[5]:>6} {columns[6]:>13}"
        )
        self.stdout.write(header)
        self.stdout.write("  " + "-" * (len(header) - 2))
        for role in roles:
            pooled = totals[role]
            tp, fn, fp, normal = pooled["tp"], pooled["fn"], pooled["fp"], pooled["normal"]
            if tp + fn == 0:
                self.stdout.write(f"  {text['roles'][role]:<18} {text['no_windows']}")
                continue
            self.stdout.write(
                f"  {text['roles'][role]:<18} {score(_ratio(tp, tp + fp), lang):>9} {score(_ratio(tp, tp + fn), lang):>7} "
                f"{score(_ratio(2 * tp, 2 * tp + fp + fn), lang):>6} {tp:>10} {fn:>6} {f'{fp}/{normal}':>13}"
            )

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
            diagnostics = config.get("training_diagnostics") or {}
            if diagnostics.get("fit_sample_count") is not None:
                self.stdout.write(
                    f"    training data ({diagnostics.get('split_strategy', '—')}): "
                    f"fit {diagnostics.get('fit_sample_count')} windows / {diagnostics.get('fit_day_count', '—')} days | "
                    f"calibration {diagnostics.get('calibration_alert_count', '—')}/{diagnostics.get('calibration_sample_count', '—')} "
                    f"alerts ({_percent(diagnostics.get('calibration_alert_rate'))}) | "
                    f"validation {diagnostics.get('validation_alert_count', '—')}/{diagnostics.get('validation_sample_count', '—')} "
                    f"alerts ({_percent(diagnostics.get('validation_alert_rate'))})"
                )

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
