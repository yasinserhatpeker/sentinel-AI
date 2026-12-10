"""Ask the provider about single-fault incidents twice: with the raw metric context of
root-cause-context.v2 and with the grounded context of v3. Nothing is written.

This is the one command that calls the external provider for past incidents. It runs only
with --confirm-external-calls and is capped, so a mistaken run cannot send many requests.
"""

import time
from collections import Counter

from django.core.management.base import BaseCommand, CommandError

from sentinel.incidents.analysis import PROMPT_VERSION, TransientProviderError, build_incident_context, call_external_llm
from sentinel.management.commands.model_data_growth import _parse_utc
from sentinel.management.commands.show_analysis_accuracy import experiment_incident
from sentinel.models import FaultExperiment

from ._report_text import LANGUAGES, rate

MAX_INCIDENTS = 30
# The provider answers 503 now and then; the analysis task re-queues those, so this
# command waits and asks again instead of counting them as wrong answers.
TRANSIENT_ATTEMPTS = 3
TRANSIENT_WAIT_SECONDS = 15
ARMS = ("raw", "grounded")
TEXT = {
    "tr": {
        "title": "BAĞLAM KARŞILAŞTIRMASI  ·  {prompt}  ·  {start} – {end} UTC",
        "intro": "Yalnızca tek arızalı olaylar. Her olay iki kez soruldu: ham metriklerle ve normal değer, başlangıç sırası, çağrı ilişkileriyle. Hiçbir sonuç kaydedilmedi.",
        "arms": {"raw": "Ham bağlam", "grounded": "Zengin bağlam"},
        "columns": ("Bağlam", "Kök servis doğru", "Geçersiz cevap"),
        "row": "  {time}  {fault:<20} {service:<18} ham: {raw:<18} zengin: {grounded}",
        "failed": "hata ({code})",
        "empty": "Bu aralıkta tek arızalı olay yok.",
    },
    "en": {
        "title": "CONTEXT COMPARISON  ·  {prompt}  ·  {start} to {end} UTC",
        "intro": "Single-fault incidents only. Each was asked twice: with raw metrics, and with normal values, onset order and calls. Nothing was stored.",
        "arms": {"raw": "Raw context", "grounded": "Grounded context"},
        "columns": ("Context", "Root service correct", "Invalid answer"),
        "row": "  {time}  {fault:<20} {service:<18} raw: {raw:<18} grounded: {grounded}",
        "failed": "error ({code})",
        "empty": "No single-fault incident in this range.",
    },
}


def raw_context(context: dict) -> dict:
    """The same incident as root-cause-context.v2 saw it: raw metric maps only."""

    stripped = {key: value for key, value in context.items() if key not in ("onset_minutes", "calls", "membership_count")}
    stripped["decisions"] = [
        {key: value for key, value in row.items() if key not in ("deviations", "minutes_from_start")}
        for row in context.get("decisions", [])
    ]
    return stripped


def single_fault_incidents(experiments):
    """(experiment, incident) pairs whose incident holds no other experiment."""

    matched = [(experiment, experiment_incident(experiment)) for experiment in experiments]
    holders = Counter(incident.pk for _experiment, incident in matched if incident is not None)
    return [(experiment, incident) for experiment, incident in matched if incident is not None and holders[incident.pk] == 1]


class Command(BaseCommand):
    help = (
        "Call the configured LLM provider for single-fault incidents with the raw (v2) and grounded (v3) "
        "context and report root_service accuracy for each. Writes nothing. Needs --confirm-external-calls."
    )

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True, help="ISO 8601 UTC start of the experiments")
        parser.add_argument("--end", required=True, help="ISO 8601 UTC end")
        parser.add_argument("--limit", type=int, default=16, help=f"Most incidents to ask about (1-{MAX_INCIDENTS})")
        parser.add_argument("--pause", type=float, default=4.0, help="Seconds between provider calls (0-60)")
        parser.add_argument("--lang", choices=LANGUAGES, default="tr")
        parser.add_argument("--confirm-external-calls", action="store_true",
                            help="Required: this command sends redacted incident context to the external provider")

    def _ask(self, context, lang):
        for attempt in range(1, TRANSIENT_ATTEMPTS + 1):
            try:
                return call_external_llm(context, lang)
            except TransientProviderError:
                if attempt == TRANSIENT_ATTEMPTS:
                    raise
                time.sleep(TRANSIENT_WAIT_SECONDS)

    def handle(self, *args, **options):
        if not options["confirm_external_calls"]:
            raise CommandError("confirm_external_calls_required")
        start, end, lang = _parse_utc(options["start"]), _parse_utc(options["end"]), options["lang"]
        if start >= end:
            raise CommandError("start_must_be_before_end")
        if not 1 <= options["limit"] <= MAX_INCIDENTS:
            raise CommandError(f"limit must be between 1 and {MAX_INCIDENTS}")
        if not 0 <= options["pause"] <= 60:
            raise CommandError("pause must be between 0 and 60 seconds")
        text = TEXT[lang]
        experiments = FaultExperiment.objects.filter(
            environment="local", status=FaultExperiment.Status.COMPLETED, started_at__gte=start, started_at__lt=end,
        ).order_by("started_at")
        pairs = single_fault_incidents(experiments)[: options["limit"]]
        rule = "=" * 96
        self.stdout.write(rule)
        self.stdout.write(" " + text["title"].format(prompt=PROMPT_VERSION, start=f"{start:%Y-%m-%d %H:%M}", end=f"{end:%Y-%m-%d %H:%M}"))
        self.stdout.write(" " + text["intro"])
        self.stdout.write(rule)
        if not pairs:
            self.stdout.write(text["empty"])
            return
        totals = {arm: Counter() for arm in ARMS}
        first = True
        for experiment, incident in pairs:
            context = build_incident_context(incident)
            answers = {}
            for arm, arm_context in (("raw", raw_context(context)), ("grounded", context)):
                if not first:
                    time.sleep(options["pause"])
                first = False
                totals[arm]["asked"] += 1
                try:
                    _model, result = self._ask(arm_context, lang)
                except ValueError as error:
                    totals[arm]["invalid"] += 1
                    answers[arm] = text["failed"].format(code=str(error)[:40])
                    continue
                suggested = result.get("root_service", "")
                totals[arm]["correct"] += int(suggested == experiment.service)
                answers[arm] = ("✓ " if suggested == experiment.service else "✗ ") + suggested
            self.stdout.write(text["row"].format(
                time=f"{experiment.started_at:%m-%d %H:%M}", fault=experiment.fault_type, service=experiment.service,
                raw=answers["raw"], grounded=answers["grounded"],
            ))
        self.stdout.write("")
        columns = text["columns"]
        self.stdout.write(f"  {columns[0]:<16} {columns[1]:>20}  {columns[2]:>16}")
        for arm in ARMS:
            row = totals[arm]
            self.stdout.write(
                f"  {text['arms'][arm]:<16} {rate(row['correct'], row['asked'], lang):>20}  {rate(row['invalid'], row['asked'], lang):>16}"
            )
