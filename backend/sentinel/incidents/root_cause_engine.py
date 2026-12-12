"""Deterministic root-cause finding: no external call, same input gives the same finding.

The root is the service whose own signals changed meaningfully first; among services with
the same onset, the one whose metric rose most against its normal, then the strongest robust
score, then the name for a stable tie-break. Correlation, the incident finding and the
benchmarks share this rule. The finding text comes from fixed Turkish and English templates
filled with stored values and cites the evidence IDs it used.
"""

from __future__ import annotations

ENGINE_VERSION = "sentinel-root-cause-engine.v1"
ROOT_RULE = "earliest_meaningful_deviation"
# The same membership bound as the incident context, so the stored root and the finding agree.
ROOT_MEMBER_LIMIT = 20
MAX_STEPS = 5
MAX_ALTERNATIVES = 3
MAX_METRIC_STEPS = 3
CONFIDENCE = {"high": 0.8, "medium": 0.6, "low": 0.4}


def _strength(rows: list[dict]) -> tuple[float, float]:
    rows = rows or [{}]
    return (
        max((row.get("change") or 0) for row in rows),
        max(abs(row.get("score") or 0) for row in rows),
    )


def rank_services(onset: dict, deviations: dict[str, list[dict]]) -> list[str]:
    """Services with an onset, most likely root first: earliest onset, then the largest change
    against normal, then the strongest robust score, then the name."""

    def key(service):
        change, score = _strength(deviations.get(service))
        return (onset[service], -change, -score, service)

    return sorted(onset, key=key)


def choose_root(onset: dict, deviations: dict[str, list[dict]]) -> str | None:
    """Root service from each service's onset and its deviations; ``None`` without an onset."""

    ranking = rank_services(onset, deviations)
    return ranking[0] if ranking else None


def incident_root(incident) -> tuple[str | None, list[str]]:
    """Root service of a stored incident and the decision IDs that set its onset.

    Only deviations measured against enough normal history count; a member without them
    gives no onset. Returns ``(None, [])`` when no member has a meaningful deviation.
    """

    from .analysis import _service_baselines, metric_deviations

    memberships = list(
        incident.memberships.select_related("decision__feature")
        .order_by("decision__feature__window_start", "decision_id")[:ROOT_MEMBER_LIMIT]
    )
    baselines = _service_baselines(incident, [membership.decision.feature for membership in memberships])
    onset: dict = {}
    deviations: dict[str, list[dict]] = {}
    evidence: dict[str, list[str]] = {}
    for membership in memberships:
        decision = membership.decision
        feature = decision.feature
        rows = [
            row for row in metric_deviations(feature, baselines[(feature.service, feature.schema_version)])
            if row["normal"] is not None
        ]
        if not rows:
            continue
        start = feature.window_start
        if decision.service not in onset or start < onset[decision.service]:
            onset[decision.service] = start
            evidence[decision.service] = []
        deviations.setdefault(decision.service, []).extend(rows)
        if start == onset[decision.service]:
            evidence[decision.service].append(str(decision.pk))
    root = choose_root(onset, deviations)
    return root, evidence.get(root, []) if root else []


# Plain metric names and the check that fits each signal. The LLM prompt states the same
# checks in its reasoning rules; both read the root service's own changes first.
METRICS = {
    "latency_p95_ms": {
        "tr": "yanıt süresi", "en": "response time", "unit": "ms",
        "check": {"tr": "{s} servisinin yavaş çalışan uç noktalarını ve yaptığı çağrıları inceleyin.",
                  "en": "Check the slow endpoints of {s} and the calls it makes."},
    },
    "db_query_p95_ms": {
        "tr": "veri tabanı sorgu süresi", "en": "database query time", "unit": "ms",
        "check": {"tr": "{s} servisinin yavaş sorgularını ve veri tabanı bağlantı havuzunu kontrol edin.",
                  "en": "Check the slow queries and the database connection pool of {s}."},
    },
    "queue_depth_max": {
        "tr": "kuyrukta bekleyen iş sayısı", "en": "number of queued jobs", "unit": "",
        "check": {"tr": "{s} servisinin işçilerinin çalıştığını ve kaç tüketici olduğunu kontrol edin.",
                  "en": "Check that the workers of {s} are running and how many consumers there are."},
    },
    "queue_oldest_age_max_seconds": {
        "tr": "kuyruktaki en eski işin bekleme süresi", "en": "wait time of the oldest queued job", "unit": "sn",
        "unit_en": "s",
        "check": {"tr": "{s} servisinin işçilerinin çalıştığını ve kaç tüketici olduğunu kontrol edin.",
                  "en": "Check that the workers of {s} are running and how many consumers there are."},
    },
    "failed_task_count": {
        "tr": "başarısız iş sayısı", "en": "number of failed jobs", "unit": "",
        "check": {"tr": "{s} servisinde hangi işlerin başarısız olduğunu ve son sürümü kontrol edin.",
                  "en": "Check which jobs fail in {s} and what changed in its latest release."},
    },
    "memory_average_mb": {
        "tr": "bellek kullanımı", "en": "memory use", "unit": "MB",
        "check": {"tr": "{s} servisinin bellek artışını ve son yeniden başlatmalarını kontrol edin.",
                  "en": "Check the memory growth and recent restarts of {s}."},
    },
    "cpu_average": {
        "tr": "işlemci kullanımı", "en": "CPU use", "unit": "%",
        "check": {"tr": "{s} servisinde yoğun çalışan kod yollarını ve istek hacmini inceleyin.",
                  "en": "Check the busy code paths and the request volume of {s}."},
    },
    "error_rate": {
        "tr": "hata oranı", "en": "error rate", "unit": "%", "percent": True,
        "check": {"tr": "{s} servisinde hangi uç noktaların hata döndürdüğünü ve son sürümü kontrol edin.",
                  "en": "Check which endpoints of {s} return errors and what changed in its latest release."},
    },
    "request_count": {
        "tr": "istek sayısı", "en": "request count", "unit": "",
        "check": {"tr": "{s} servisine gelen ek trafiğin hangi servisten ya da istemciden geldiğini kontrol edin.",
                  "en": "Check which service or client sends the extra traffic to {s}."},
    },
}

TEXT = {
    "tr": {
        "reason": "{s} servisinde {metric} normalde {normal} iken {value} oldu{ratio}.",
        "ratio": " (normalin {change} katı)",
        "first": " Bu değişim diğer servislerden önce başladı.",
        "same": " Bu değişim olayın başında görüldü.",
        "unmeasured": "{s} servisinin ölçümleri olağan davranışından ayrıldı. Karşılaştırma için yeterli geçmiş ölçüm yok.",
        "inspect": "Önce {s} servisinin bu olaydaki ölçümlerine bakın.",
        "effects": "{services} bu sorundan etkilenmiş görünüyor. Sorun giderilince bu servislerin de düzeldiğini kontrol edin.",
        "effect": "{services} bu sorundan etkilenmiş görünüyor. Sorun giderilince bu servisin de düzeldiğini kontrol edin.",
        "release": "{s} servisine olaydan {m} dakika önce {d} sürümü yayınlandı. Bu sürümdeki değişiklikleri kontrol edin.",
        "release_now": "{s} servisine olayla aynı sırada {d} sürümü yayınlandı. Bu sürümdeki değişiklikleri kontrol edin.",
        "alternative": "{s} servisinde de {metric} normalde {normal} iken {value} oldu.",
        "join": " ve ",
    },
    "en": {
        "reason": "The {metric} of {s} went from a normal {normal} to {value}{ratio}.",
        "ratio": " ({change}× normal)",
        "first": " This change started before the other services.",
        "same": " This change appeared at the start of the incident.",
        "unmeasured": "The measurements of {s} moved away from its usual behaviour. There is not enough history to compare them with.",
        "inspect": "Start with the measurements of {s} in this incident.",
        "effects": "{services} look affected by this problem. Once it is fixed, check that these services recover too.",
        "effect": "{services} looks affected by this problem. Once it is fixed, check that it recovers too.",
        "release": "Release {d} of {s} went out {m} minutes before the incident. Check the changes in that release.",
        "release_now": "Release {d} of {s} went out at the time of the incident. Check the changes in that release.",
        "alternative": "The {metric} of {s} also went from a normal {normal} to {value}.",
        "join": " and ",
    },
}


def _number(value: float, language: str) -> str:
    text = f"{value:.0f}" if abs(value) >= 10 else f"{value:.1f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if language == "tr" else text


def _amount(field: str, value: float, language: str) -> str:
    meta = METRICS[field]
    if meta.get("percent"):
        value = value * 100
    unit = meta.get("unit_en", meta["unit"]) if language == "en" else meta["unit"]
    number = _number(value, language)
    if unit == "%":
        return f"%{number}" if language == "tr" else f"{number}%"
    return f"{number} {unit}".strip()


def _measured(context: dict) -> tuple[dict, dict, dict]:
    """Per service: onset (minutes), measured deviations, and decision IDs at the onset."""

    onset: dict = {}
    deviations: dict[str, list[dict]] = {}
    evidence: dict[str, list[str]] = {}
    for row in context.get("decisions", []):
        rows = [dev for dev in row.get("deviations", []) if dev.get("normal") is not None and dev.get("metric") in METRICS]
        if not rows:
            continue
        service, minute = row["service"], row.get("minutes_from_start", 0)
        if service not in onset or minute < onset[service]:
            onset[service] = minute
            evidence[service] = []
        deviations.setdefault(service, []).extend(rows)
        if minute == onset[service]:
            evidence[service].append(row["evidence_id"])
    return onset, deviations, evidence


def _from_zero(row: dict) -> bool:
    """A signal that is normally zero and now is not, such as failed jobs going from 0 to 120.
    It has no ratio, but it is the clearest change an operator can see."""

    return row.get("normal") == 0 and (row.get("value") or 0) > 0


def _lead_key(row: dict) -> tuple:
    return (_from_zero(row), (row.get("change") or 0), abs(row.get("score") or 0))


def _strongest(rows: list[dict]) -> list[dict]:
    """One row per metric for the finding text: signals that left zero first, then the largest
    change, then the strongest score. The root ranking above keeps its own rule."""

    best: dict[str, dict] = {}
    for row in rows:
        current = best.get(row["metric"])
        if current is None or _lead_key(row) > _lead_key(current):
            best[row["metric"]] = row
    return sorted(best.values(), key=lambda row: (not _from_zero(row), -(row.get("change") or 0), -abs(row.get("score") or 0), row["metric"]))


def _band(root: str, onset: dict, deviations: dict) -> str:
    """High when the root changed first and most; low when a rival changed at the same time
    and almost as much."""

    def top(service):
        return max((row.get("change") or 0) for row in deviations[service])

    others = [service for service in onset if service != root]
    if not others:
        return "high"
    rivals = [service for service in others if onset[service] == onset[root]]
    if not rivals:
        return "high" if top(root) >= max(top(service) for service in others) else "medium"
    return "medium" if top(root) >= 2 * max(top(service) for service in rivals) else "low"


def incident_finding(context: dict, language: str = "tr") -> dict | None:
    """The finding for an incident context, in the shape of an LLM result; None without members."""

    services = context.get("services") or []
    if not services or language not in TEXT:
        return None
    text = TEXT[language]
    onset, deviations, evidence = _measured(context)
    root = choose_root(onset, deviations)
    steps: list[str] = []
    alternatives: list[str] = []
    lead_metric = None
    if root is None:
        # No member has enough history to compare with: the earliest flagged member stands.
        first = next(iter(context.get("decisions") or []), None)
        root = first["service"] if first and first["service"] in services else services[0]
        cited = [row["evidence_id"] for row in context.get("decisions", []) if row["service"] == root][:1]
        cause = text["unmeasured"].format(s=root)
        steps.append(text["inspect"].format(s=root))
        band = "low"
    else:
        rows = _strongest(deviations[root])
        lead = rows[0]
        lead_metric = lead["metric"]
        ratio = text["ratio"].format(change=_number(lead["change"], language)) if lead.get("change") else ""
        earliest = all(onset[service] > onset[root] for service in onset if service != root)
        metric = METRICS[lead["metric"]][language]
        cause = text["reason"].format(
            s=root, metric=metric, normal=_amount(lead["metric"], lead["normal"], language),
            value=_amount(lead["metric"], lead["value"], language), ratio=ratio,
        ) + (text["first"] if earliest and len(onset) > 1 else text["same"])
        if language == "en":
            cause = cause[0].upper() + cause[1:]
        cited = list(evidence[root])
        seen_checks = set()
        for row in rows[:MAX_METRIC_STEPS]:
            check = METRICS[row["metric"]]["check"][language].format(s=root)
            if check not in seen_checks:
                seen_checks.add(check)
                steps.append(check)
        band = _band(root, onset, deviations)
        for service in sorted((item for item in onset if item != root), key=lambda item: (onset[item], item))[:MAX_ALTERNATIVES]:
            other = _strongest(deviations[service])[0]
            alternatives.append(text["alternative"].format(
                s=service, metric=METRICS[other["metric"]][language],
                normal=_amount(other["metric"], other["normal"], language),
                value=_amount(other["metric"], other["value"], language),
            ))
    releases = sorted(
        (row for row in context.get("deployments", []) if row.get("service") == root and row.get("minutes_before_start", -1) >= 0),
        key=lambda row: row["minutes_before_start"],
    )
    if releases:
        release = releases[0]
        template = text["release"] if release["minutes_before_start"] > 0 else text["release_now"]
        steps.insert(0, template.format(s=root, d=release["deployment_id"], m=release["minutes_before_start"]))
        cited.append(release["evidence_id"])
    affected = [service for service in services if service != root]
    if affected:
        steps.append(text["effects" if len(affected) > 1 else "effect"].format(services=", ".join(affected[:-1]) + (text["join"] if len(affected) > 1 else "") + affected[-1]))
    return {
        "probable_root_cause": cause, "root_service": root,
        "confidence": CONFIDENCE[band], "confidence_band": band,
        "evidence_ids": cited, "alternative_hypotheses": alternatives, "next_steps": steps[:MAX_STEPS],
        "engine_version": ENGINE_VERSION, "language": language,
        # Additive: the measurement the finding is about, so the chart and evidence open on it.
        "lead_metric": lead_metric,
    }
