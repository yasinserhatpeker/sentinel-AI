"""Score incidents, the built-in finding and stored LLM suggestions against fault-experiment ground truth.

Read-only: nothing is written and the external provider is never called. The built-in finding
is recomputed from stored decisions, as the dashboard does.
"""

from collections import Counter
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError

from sentinel.incidents.analysis import build_incident_context
from sentinel.incidents.root_cause_engine import incident_finding
from sentinel.management.commands.model_data_growth import _parse_utc
from sentinel.models import DetectionDecision, FaultExperiment, Incident, IncidentAnalysis

from ._report_text import LANGUAGES, rate

# A fault's own windows plus the window right after it, where recovery still shows.
WINDOW_MARGIN = timedelta(minutes=5)
FAULT_TYPES = [choice for choice, _label in FaultExperiment.FaultType.choices]
TEXT = {
    "tr": {
        "title": "OLAY VE ÖNERİ DOĞRULUĞU  ·  {start} – {end} UTC",
        "intro": "Her tamamlanmış arıza deneyi, bu deneyin sapmasını içeren olayla eşleştirildi. Yalnızca kayıtlı sonuçlar okunur.",
        "columns": ("Arıza türü", "Deney", "Olay bulundu", "Olay kök servisi doğru", "Bulgu kök servisi doğru", "LLM kök servisi doğru"),
        "fault_types": {
            "high_latency": "Yüksek gecikme", "error_burst": "Hata patlaması", "database_slowdown": "Veritabanı yavaşlığı",
            "queue_backlog": "Kuyruk birikmesi", "cpu_spike": "CPU yükü", "database_load": "Veritabanı yükü",
            "memory_pressure": "Bellek baskısı", "task_failure": "Başarısız işler",
        },
        "total": "Toplam",
        "shared": "Birden fazla deneyin düştüğü olay: {shared} olay, {experiments} deney. Bu deneylerin önerisi ayrı ölçülemez.",
        "unscorable": "Puanlanamayan öneri: {count} (kök servis alanı olmayan eski sonuçlar ya da paylaşılan olaylar).",
        "empty": "Bu aralıkta tamamlanmış arıza deneyi yok.",
        "unmatched": "Arızası olmayan olay: {count} (bu aralıkta başlayıp hiçbir deneyle eşleşmeyen, boş uyarıların açtığı olaylar).",
    },
    "en": {
        "title": "INCIDENT AND SUGGESTION ACCURACY  ·  {start} to {end} UTC",
        "intro": "Each completed fault experiment is matched to the incident holding its deviation. Stored results only.",
        "columns": ("Fault type", "Runs", "Incident found", "Incident root correct", "Finding root correct", "LLM root correct"),
        "fault_types": {choice: label for choice, label in FaultExperiment.FaultType.choices},
        "total": "Total",
        "shared": "Incidents holding more than one experiment: {shared} incidents, {experiments} experiments. Their suggestions cannot be scored apart.",
        "unscorable": "Unscorable suggestions: {count} (older results without a root service field, or shared incidents).",
        "empty": "No completed fault experiment in this range.",
        "unmatched": "Incidents without a fault: {count} (started in this range and matched to no experiment, opened by false alarms).",
    },
}


def experiment_incident(experiment: FaultExperiment):
    """The incident holding the first linked anomaly of the injected service during the fault."""

    end = experiment.stopped_at or experiment.expires_at
    decision = (
        DetectionDecision.objects.filter(
            environment=experiment.environment, service=experiment.service, is_anomaly=True,
            incident_membership__isnull=False,
            feature__window_start__gte=experiment.started_at - WINDOW_MARGIN,
            feature__window_start__lt=end + WINDOW_MARGIN,
        )
        .select_related("incident_membership__incident")
        .order_by("feature__window_start")
        .first()
    )
    return decision.incident_membership.incident if decision else None


def score_experiments(experiments) -> dict:
    """Per fault type: runs, incidents found, incident root, built-in finding and LLM suggestion matches."""

    rows = {fault_type: Counter() for fault_type in FAULT_TYPES}
    matched = []
    for experiment in experiments:
        incident = experiment_incident(experiment)
        row = rows[experiment.fault_type]
        row["runs"] += 1
        matched.append((experiment, incident))
        if incident is None:
            continue
        row["incident"] += 1
        row["root"] += int(incident.root_service == experiment.service)
    holders = Counter(incident.pk for _experiment, incident in matched if incident is not None)
    unscorable = 0
    for experiment, incident in matched:
        if incident is None:
            continue
        if holders[incident.pk] == 1:
            rows[experiment.fault_type]["own"] += 1
            finding = incident_finding(build_incident_context(incident)) or {}
            rows[experiment.fault_type]["finding_scored"] += 1
            rows[experiment.fault_type]["finding"] += int(finding.get("root_service") == experiment.service)
        analysis = (
            IncidentAnalysis.objects.filter(incident=incident, status=IncidentAnalysis.Status.COMPLETE)
            .order_by("-completed_at").first()
        )
        if analysis is None:
            continue
        suggested = (analysis.result or {}).get("root_service")
        if not suggested or holders[incident.pk] > 1:
            unscorable += 1
            continue
        rows[experiment.fault_type]["suggestion_scored"] += 1
        rows[experiment.fault_type]["suggestion"] += int(suggested == experiment.service)
    shared = [pk for pk, total in holders.items() if total > 1]
    return {
        "rows": rows, "unscorable": unscorable, "matched_incidents": set(holders),
        "shared_incidents": len(shared), "shared_experiments": sum(holders[pk] for pk in shared),
    }


def unmatched_incidents(start, end, matched) -> int:
    """Incidents that started in the range and hold no experiment's fault: false alarms."""

    return Incident.objects.filter(environment="local", started_at__gte=start, started_at__lt=end).exclude(pk__in=matched).count()


class Command(BaseCommand):
    help = (
        "Match completed fault experiments to incidents and report how often the incident's root "
        "service, the built-in finding and the stored LLM root_service name the injected service. Read-only."
    )

    def add_arguments(self, parser):
        parser.add_argument("--start", required=True, help="ISO 8601 UTC start of the experiments to score")
        parser.add_argument("--end", required=True, help="ISO 8601 UTC end")
        parser.add_argument("--lang", choices=LANGUAGES, default="tr", help="Output language (default tr)")

    def handle(self, *args, **options):
        start, end, lang = _parse_utc(options["start"]), _parse_utc(options["end"]), options["lang"]
        if start >= end:
            raise CommandError("start_must_be_before_end")
        text = TEXT[lang]
        experiments = FaultExperiment.objects.filter(
            environment="local", status=FaultExperiment.Status.COMPLETED,
            started_at__gte=start, started_at__lt=end,
        ).order_by("started_at")
        rule = "=" * 92
        self.stdout.write(rule)
        self.stdout.write(" " + text["title"].format(start=f"{start:%Y-%m-%d %H:%M}", end=f"{end:%Y-%m-%d %H:%M}"))
        self.stdout.write(" " + text["intro"])
        self.stdout.write(rule)
        if not experiments.exists():
            self.stdout.write(text["empty"])
            return
        scored = score_experiments(experiments)
        columns = text["columns"]
        header = f"  {columns[0]:<22} {columns[1]:>5}  {columns[2]:>14}  {columns[3]:>22}  {columns[4]:>23}  {columns[5]:>22}"
        line = "  " + "-" * (len(header) - 2)
        self.stdout.write(header)
        self.stdout.write(line)
        total = Counter()
        for fault_type, row in scored["rows"].items():
            if not row["runs"]:
                continue
            total.update(row)
            self.stdout.write(self._row(text["fault_types"][fault_type], row, lang))
        self.stdout.write(line)
        self.stdout.write(self._row(text["total"], total, lang))
        self.stdout.write("")
        if scored["shared_incidents"]:
            self.stdout.write(text["shared"].format(shared=scored["shared_incidents"], experiments=scored["shared_experiments"]))
        self.stdout.write(text["unscorable"].format(count=scored["unscorable"]))
        self.stdout.write(text["unmatched"].format(count=unmatched_incidents(start, end, scored["matched_incidents"])))

    def _row(self, label: str, row: Counter, lang: str) -> str:
        return (
            f"  {label:<22} {row['runs']:>5}  {rate(row['incident'], row['runs'], lang):>14}  "
            f"{rate(row['root'], row['runs'], lang):>22}  {rate(row['finding'], row['finding_scored'], lang):>23}  "
            f"{rate(row['suggestion'], row['suggestion_scored'], lang):>22}"
        )
