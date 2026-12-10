"""Score the LLM root-cause answer on public RCAEval cases it has never seen. Writes nothing.

Each sampled case is answered three ways: by a no-LLM rule (earliest, largest change), by
the LLM with raw metric values and by the LLM with the grounded context. Without
--confirm-external-calls only the rule runs, so a dry run sends nothing.
"""

import time
import zipfile
from collections import Counter, defaultdict

from django.core.management.base import BaseCommand, CommandError

from sentinel.detection.benchmarks.rcaeval import SUBSETS
from sentinel.detection.benchmarks.rcaeval_llm import MAX_CASES, case_context, case_label, case_minutes, rule_root, sample_cases, subset_max_bytes
from sentinel.incidents.analysis import PROMPT_VERSION, TransientProviderError, call_external_llm
from sentinel.management.commands.compare_analysis_context import TRANSIENT_ATTEMPTS, TRANSIENT_WAIT_SECONDS, raw_context

from ._report_text import LANGUAGES, rate

ARMS = ("rule", "raw", "grounded")
TEXT = {
    "tr": {
        "title": "RCAEVAL KÖK SERVİS ÖLÇÜMÜ  ·  {subset}  ·  {prompt}  ·  tohum {seed}",
        "intro": "Herkese açık, daha önce görülmemiş vakalar. Kural: LLM yok, en erken ve en çok değişen servis. Hiçbir sonuç kaydedilmedi.",
        "dry": "LLM çağrısı yapılmadı (--confirm-external-calls yok); yalnızca kural ölçüldü.",
        "arms": {"rule": "Kural (LLM yok)", "raw": "LLM, ham bağlam", "grounded": "LLM, zengin bağlam"},
        "columns": ("Yöntem", "Kök servis doğru", "Geçersiz cevap"),
        "by_fault": "Arıza türüne göre doğru (kural / ham / zengin)",
        "no_signal": "sinyal yok",
        "failed": "hata ({code})",
        "skipped": "Belirgin değişim olmayan vaka: {count} (yanlış sayıldı)",
    },
    "en": {
        "title": "RCAEVAL ROOT SERVICE SCORE  ·  {subset}  ·  {prompt}  ·  seed {seed}",
        "intro": "Public, unseen cases. Rule: no LLM, the earliest service with the largest change. Nothing was stored.",
        "dry": "No LLM call made (no --confirm-external-calls); only the rule was scored.",
        "arms": {"rule": "Rule (no LLM)", "raw": "LLM, raw context", "grounded": "LLM, grounded context"},
        "columns": ("Method", "Root service correct", "Invalid answer"),
        "by_fault": "Correct by fault type (rule / raw / grounded)",
        "no_signal": "no signal",
        "failed": "error ({code})",
        "skipped": "Cases with no clear change: {count} (counted wrong)",
    },
}


class Command(BaseCommand):
    help = (
        "Score root_service on a seeded, stratified sample of RCAEval cases: a no-LLM rule, the LLM with raw "
        "values and the LLM with the grounded context. Writes nothing. LLM arms need --confirm-external-calls."
    )

    def add_arguments(self, parser):
        parser.add_argument("archive", help="Path to a public RCAEval archive, for example RE2-SS.zip")
        parser.add_argument("--subset", required=True, choices=sorted(SUBSETS))
        parser.add_argument("--limit", type=int, default=30, help=f"Cases to sample (1-{MAX_CASES})")
        parser.add_argument("--seed", type=int, default=7, help="Sample seed; change it after any prompt change")
        parser.add_argument("--pause", type=float, default=4.0, help="Seconds between provider calls (0-60)")
        parser.add_argument("--lang", choices=LANGUAGES, default="tr")
        parser.add_argument("--confirm-external-calls", action="store_true",
                            help="Send aliased, bounded case context to the external provider (two calls per case)")

    def _ask(self, context, lang):
        for attempt in range(1, TRANSIENT_ATTEMPTS + 1):
            try:
                return call_external_llm(context, lang)
            except TransientProviderError:
                if attempt == TRANSIENT_ATTEMPTS:
                    raise
                time.sleep(TRANSIENT_WAIT_SECONDS)

    def handle(self, *args, **options):
        if not 0 <= options["pause"] <= 60:
            raise CommandError("pause must be between 0 and 60 seconds")
        lang, subset, external = options["lang"], options["subset"], options["confirm_external_calls"]
        text = TEXT[lang]
        try:
            archive = zipfile.ZipFile(options["archive"])
            names = sample_cases(archive, subset, options["limit"], options["seed"])
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
            raise CommandError(str(error)) from error
        arms = ARMS if external else ("rule",)
        rule = "=" * 96
        self.stdout.write(rule)
        self.stdout.write(" " + text["title"].format(subset=subset, prompt=PROMPT_VERSION, seed=options["seed"]))
        self.stdout.write(" " + text["intro"])
        if not external:
            self.stdout.write(" " + text["dry"])
        self.stdout.write(rule)
        totals = {arm: Counter() for arm in arms}
        by_fault = defaultdict(lambda: {arm: Counter() for arm in arms})
        skipped = 0
        first = True
        for name in names:
            root, fault = case_label(name)
            try:
                context = case_context(case_minutes(archive, name, subset_max_bytes(subset)))
            except (OSError, ValueError, KeyError) as error:
                raise CommandError(f"{name}: {error}") from error
            answers = {}
            for arm in arms:
                totals[arm]["asked"] += 1
                by_fault[fault][arm]["asked"] += 1
            if context is None:
                skipped += 1
                answers = {arm: text["no_signal"] for arm in arms}
            else:
                answers["rule"] = rule_root(context)
                for arm, arm_context in (("raw", raw_context(context)), ("grounded", context)):
                    if not external:
                        break
                    if not first:
                        time.sleep(options["pause"])
                    first = False
                    try:
                        _model, result = self._ask(arm_context, lang)
                    except ValueError as error:
                        totals[arm]["invalid"] += 1
                        answers[arm] = text["failed"].format(code=str(error)[:40])
                        continue
                    answers[arm] = result.get("root_service", "")
                for arm in arms:
                    if answers.get(arm) == root:
                        totals[arm]["correct"] += 1
                        by_fault[fault][arm]["correct"] += 1
            marks = "  ".join(
                f"{arm}: {'✓' if answers.get(arm) == root else '✗'} {answers.get(arm, '')}"[:34].ljust(34) for arm in arms
            )
            self.stdout.write(f"  {name.split('/')[1] + '/' + name.split('/')[2]:<34} {marks}")
        self.stdout.write("")
        columns = text["columns"]
        self.stdout.write(f"  {columns[0]:<22} {columns[1]:>20}  {columns[2]:>16}")
        for arm in arms:
            row = totals[arm]
            invalid = rate(row["invalid"], row["asked"], lang) if arm != "rule" else "-"
            self.stdout.write(f"  {text['arms'][arm]:<22} {rate(row['correct'], row['asked'], lang):>20}  {invalid:>16}")
        if skipped:
            self.stdout.write("  " + text["skipped"].format(count=skipped))
        self.stdout.write("")
        self.stdout.write("  " + text["by_fault"])
        for fault in sorted(by_fault):
            cells = " / ".join(f"{by_fault[fault][arm]['correct']}/{by_fault[fault][arm]['asked']}" for arm in arms)
            self.stdout.write(f"    {fault:<10} {cells}")
