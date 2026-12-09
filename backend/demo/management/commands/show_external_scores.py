"""Summarise stored external benchmark results (RCAEval, PetShop) in a developer terminal."""

import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from ._report_text import LANGUAGES, count, metric, score

COUNTS = ("true_positive", "false_positive", "false_negative", "true_negative")
# Results of the pre-registered run (protocol commit e02884e), stored with the code so the
# summary needs no external archive. See docs/detection/external-validation.md.
DEFAULT_RESULTS = Path(__file__).resolve().parents[2] / "detection" / "external_results" / "final-e02884e"
VARIANTS = {"A": 0.05, "B": 0.10}
TEXT = {
    "tr": {
        "title": "Dış doğrulama | varyant {variant}: contamination {value}{default} | {files} sonuç dosyası",
        "default": " (varsayılan)",
        "intro": "Geliştirme sırasında hiç incelenmemiş veri; her test vakası bir kez puanlandı, eğitimde ya da kalibrasyonda kullanılmadı.",
        "datasets": {"RCAEval": "RCAEval (Sock Shop, Train Ticket)", "PetShop": "Amazon PetShop"},
        "used": "Kullanılan veri: {models} servis modeli (her servis ve alt küme için bir model), {cases} arıza vakası, "
                "{windows} beş dakikalık test penceresi ({faults} arıza, {normal} normal), pencere başına {metrics} metrik ({names})",
        "columns": ("alt küme", "model", "vaka", "pencere", "Precision", "Recall", "F1", "yakalanan", "karşılaştırma F1"),
        "pooled": "toplam",
        "notes": (
            "yakalanan = en az bir alarm verilen arıza vakası; pencere = beş dakikalık test penceresi (arıza + normal).",
            "karşılaştırma = metrik başına robust z-score (ortanca/MAD); aynı normal pencerelerle eğitildi, eşiği modelle aynı yöntemle ayarlandı.",
        ),
    },
    "en": {
        "title": "External validation | variant {variant}: contamination {value}{default} | {files} result files",
        "default": " (default)",
        "intro": "Data never inspected during development; every test case is scored once, never used for fitting or calibration.",
        "datasets": {"RCAEval": "RCAEval (Sock Shop, Train Ticket)", "PetShop": "Amazon PetShop"},
        "used": "Data used: {models} service models (one per service and subset), {cases} fault cases, "
                "{windows} five-minute test windows ({faults} fault, {normal} normal), {metrics} metrics per window ({names})",
        "columns": ("subset", "models", "cases", "windows", "Precision", "Recall", "F1", "detected", "baseline F1"),
        "pooled": "pooled",
        "notes": (
            "detected = fault cases with at least one alarm; windows = five-minute test windows (fault + normal).",
            "baseline = per-field robust z-score (median/MAD) on the same normal windows, calibrated like the model.",
        ),
    },
}
DATASETS = (
    ("RCAEval", "https://zenodo.org/records/14590730"),
    ("PetShop", "https://github.com/amazon-science/petshop-root-cause-analysis"),
)


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _f1(tp: int, fp: int, fn: int) -> float | None:
    return _ratio(2 * tp, 2 * tp + fp + fn)


class Command(BaseCommand):
    help = (
        "Summarise the stored benchmark_rcaeval and benchmark_petshop JSON results: precision, "
        "recall, F1, detected cases and the robust z-score baseline per subset and pooled. "
        "Reads files only; nothing is trained or written."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "results", nargs="?", default=str(DEFAULT_RESULTS),
            help="Folder with <variant>-<subset>-<service>.json result files (default: the stored final run)",
        )
        parser.add_argument("--variant", choices=sorted(VARIANTS), default="A", help="Result variant (default A)")
        parser.add_argument("--lang", choices=LANGUAGES, default="tr", help="Output language (default tr)")

    def handle(self, *args, **options):
        folder = Path(options["results"])
        if not folder.is_dir():
            raise CommandError(f"results_folder_not_found:{folder}")
        variant, lang = options["variant"], options["lang"]
        text = TEXT[lang]
        files = sorted(folder.glob(f"{variant}-*.json"))
        if not files:
            raise CommandError(f"no_results_for_variant:{variant}")

        groups: dict[str, dict[str, Counter]] = {name: {} for name, _url in DATASETS}
        metrics: dict[str, set[str]] = {}
        for path in files:
            try:
                result = json.loads(path.read_text())
            except (OSError, ValueError) as error:
                raise CommandError(f"result_unreadable:{path.name}") from error
            dataset = "PetShop" if "-petshop-" in path.name else "RCAEval"
            subset = result.get("scenario") if dataset == "PetShop" else result.get("subset")
            counter = groups[dataset].setdefault(subset or "unknown", Counter())
            counter["runs"] += 1
            counter["fault_windows"] += int(result.get("test_fault_windows", 0))
            counter["normal_windows"] += int(result.get("test_normal_windows", 0))
            metrics.setdefault(dataset, set()).update(result.get("mapped_fields") or ())
            for key in COUNTS:
                counter[key] += int(result[key])
            case_level = result.get("case_level") or {}
            counter["detected"] += int(case_level.get("detected_cases", 0))
            counter["cases"] += int(case_level.get("test_cases", 0))
            baseline = result.get("baseline_robust_z") or {}
            for key in ("true_positive", "false_positive", "false_negative"):
                counter[f"baseline_{key}"] += int(baseline.get(key, 0))

        self.stdout.write(text["title"].format(
            variant=variant, value=score(VARIANTS[variant], lang).rstrip("0"),
            default=text["default"] if variant == "A" else "", files=len(files),
        ))
        self.stdout.write(text["intro"] + "\n")
        columns = text["columns"]
        for name, url in DATASETS:
            subsets = groups[name]
            if not subsets:
                continue
            total = Counter()
            for counter in subsets.values():
                total.update(counter)
            fields = sorted(metrics.get(name, ()), key=lambda field: metric(field, lang))
            self.stdout.write(f"{text['datasets'][name]} | {url}")
            self.stdout.write("  " + text["used"].format(
                models=total["runs"], cases=total["cases"],
                windows=count(total["fault_windows"] + total["normal_windows"], lang),
                faults=count(total["fault_windows"], lang), normal=count(total["normal_windows"], lang),
                metrics=len(fields), names=", ".join(metric(field, lang) for field in fields),
            ))
            self.stdout.write(
                f"  {columns[0]:<18} {columns[1]:>6} {columns[2]:>6} {columns[3]:>8} {columns[4]:>9} "
                f"{columns[5]:>7} {columns[6]:>6} {columns[7]:>9} {columns[8]:>16}"
            )
            for subset in sorted(subsets):
                self.stdout.write(self._row(subset, subsets[subset], lang))
            self.stdout.write(self._row(text["pooled"], total, lang))
            self.stdout.write("")
        for note in text["notes"]:
            self.stdout.write(note)

    def _row(self, label: str, counter: Counter, lang: str) -> str:
        tp, fp, fn = counter["true_positive"], counter["false_positive"], counter["false_negative"]
        baseline = _f1(counter["baseline_true_positive"], counter["baseline_false_positive"], counter["baseline_false_negative"])
        detected = f"{counter['detected']}/{counter['cases']}"
        windows = count(counter["fault_windows"] + counter["normal_windows"], lang)
        return (
            f"  {label:<18} {counter['runs']:>6} {counter['cases']:>6} {windows:>8} "
            f"{score(_ratio(tp, tp + fp), lang):>9} {score(_ratio(tp, tp + fn), lang):>7} "
            f"{score(_f1(tp, fp, fn), lang):>6} {detected:>9} {score(baseline, lang):>16}"
        )
