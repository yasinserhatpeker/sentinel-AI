"""Score the built-in root-cause engine on every case of an RCAEval archive. Writes nothing.

No sampling and no network access: each case becomes the product's incident context and the
engine ranks the changed services. AC@1, AC@3 and Avg@5 are reported with 95% bootstrap
intervals, next to single-part rankings (ablations) and the expected random ranking.
"""

import json
import zipfile
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from sentinel.detection.benchmarks.rcaeval import SUBSETS
from sentinel.detection.benchmarks.rcaeval_engine import ORDERINGS, score_archive, summarize
from sentinel.incidents.root_cause_engine import ENGINE_VERSION

from ._report_text import LANGUAGES

TEXT = {
    "tr": {
        "title": "RCAEVAL KÖK NEDEN SIRALAMASI  ·  {subset}  ·  {engine}",
        "intro": "Arşivdeki her vaka, örnekleme yok, dış çağrı yok. Hiçbir sonuç veritabanına yazılmadı.",
        "methods": {"engine": "Sentinel kuralı", "earliest_only": "Yalnızca en erken", "largest_change_only": "Yalnızca en çok değişen",
                    "robust_score_only": "Yalnızca sapma puanı", "random_expected": "Rastgele (beklenen)"},
        "columns": ("Yöntem", "AC@1", "AC@1 %95 aralık", "AC@3", "AC@3 %95 aralık", "AC@5", "Avg@5"),
        "cases": "Vaka: {cases}, sıralamaya hiç girmeyen kök: {unranked}",
        "by_fault": "Sentinel kuralı, arıza türüne göre AC@1",
    },
    "en": {
        "title": "RCAEVAL ROOT-CAUSE RANKING  ·  {subset}  ·  {engine}",
        "intro": "Every case of the archive, no sampling, no external call. Nothing was written to the database.",
        "methods": {"engine": "Sentinel rule", "earliest_only": "Earliest only", "largest_change_only": "Largest change only",
                    "robust_score_only": "Robust score only", "random_expected": "Random (expected)"},
        "columns": ("Method", "AC@1", "AC@1 95% CI", "AC@3", "AC@3 95% CI", "AC@5", "Avg@5"),
        "cases": "Cases: {cases}, root never ranked: {unranked}",
        "by_fault": "Sentinel rule, AC@1 by fault type",
    },
}


def _pct(value: float) -> str:
    return f"{value * 100:.1f}"


class Command(BaseCommand):
    help = "Rank root services with the built-in engine on every case of an RCAEval archive. Read-only, no network."

    def add_arguments(self, parser):
        parser.add_argument("archive", help="Path to a public RCAEval archive, for example RE1-SS.zip")
        parser.add_argument("--subset", required=True, choices=sorted(SUBSETS))
        parser.add_argument("--json", dest="json_path", help="Also write the per-case ranks and the summary to this file")
        parser.add_argument("--lang", choices=LANGUAGES, default="tr")

    def handle(self, *args, **options):
        text = TEXT[options["lang"]]
        try:
            with zipfile.ZipFile(options["archive"]) as archive:
                cases = score_archive(archive, options["subset"])
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
            raise CommandError(f"external_benchmark_failed: {error}") from error
        if not cases:
            raise CommandError("external_benchmark_no_cases")
        summary = summarize(cases)
        rule = "=" * 100
        self.stdout.write(rule)
        self.stdout.write(" " + text["title"].format(subset=options["subset"], engine=ENGINE_VERSION))
        self.stdout.write(" " + text["intro"])
        self.stdout.write(rule)
        columns = text["columns"]
        self.stdout.write(f"  {columns[0]:<26} {columns[1]:>6}  {columns[2]:>15}  {columns[3]:>6}  {columns[4]:>15}  {columns[5]:>6}  {columns[6]:>6}")
        for method in [*ORDERINGS, "random_expected"]:
            row = summary["methods"][method]
            low1, high1 = row.get("ac@1_ci", (None, None))
            low3, high3 = row.get("ac@3_ci", (None, None))
            interval1 = f"{_pct(low1)}–{_pct(high1)}" if low1 is not None else "-"
            interval3 = f"{_pct(low3)}–{_pct(high3)}" if low3 is not None else "-"
            average = _pct(row["avg@5"]) if "avg@5" in row else "-"
            self.stdout.write(
                f"  {text['methods'][method]:<26} {_pct(row['ac@1']):>6}  {interval1:>15}  {_pct(row['ac@3']):>6}  "
                f"{interval3:>15}  {_pct(row['ac@5']):>6}  {average:>6}"
            )
        self.stdout.write("")
        self.stdout.write(text["cases"].format(cases=summary["cases"], unranked=summary["unranked"]))
        self.stdout.write(text["by_fault"])
        for fault, row in summary["engine_ac@1_by_fault"].items():
            self.stdout.write(f"    {fault:<10} {_pct(row['ac@1']):>6}  ({row['cases']})")
        if options["json_path"]:
            Path(options["json_path"]).write_text(json.dumps(
                {"subset": options["subset"], "engine_version": ENGINE_VERSION, "summary": summary, "cases": cases},
                indent=1, ensure_ascii=False,
            ))
