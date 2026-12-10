"""Shared wording and number formatting for the presentation score tables (Turkish or English)."""

LANGUAGES = ("tr", "en")

METRIC_LABELS = {
    "tr": {
        "request_count": "istek sayısı",
        "latency_p95_ms": "gecikme p95",
        "cpu_average": "işlemci",
        "memory_average_mb": "bellek",
        "db_query_p95_ms": "sorgu süresi p95",
        "db_query_count": "sorgu sayısı",
        "queue_depth_max": "kuyruk",
        "queue_oldest_age_max_seconds": "en eski iş",
        "relative_to_15m.latency_p95_ms": "gecikme / 15 dk ort.",
        "relative_to_15m.db_query_p95_ms": "sorgu süresi / 15 dk ort.",
        "relative_to_15m.queue_depth_max": "kuyruk / 15 dk ort.",
        "relative_to_15m.memory_average_mb": "bellek / 15 dk ort.",
        "dependency.upstream.latency_delta_ms": "çağıran servis gecikme değişimi",
        "dependency.downstream.latency_delta_ms": "çağrılan servis gecikme değişimi",
        "time.hour_sin": "günün saati (sin)",
        "time.hour_cos": "günün saati (cos)",
        "error_rate": "hata oranı",
        "failed_task_count": "başarısız iş",
    },
    "en": {
        "request_count": "requests",
        "latency_p95_ms": "latency p95",
        "cpu_average": "CPU",
        "memory_average_mb": "memory",
        "db_query_p95_ms": "query time p95",
        "db_query_count": "query count",
        "queue_depth_max": "queue depth",
        "queue_oldest_age_max_seconds": "oldest queued task",
        "relative_to_15m.latency_p95_ms": "latency vs 15-min mean",
        "relative_to_15m.db_query_p95_ms": "query time vs 15-min mean",
        "relative_to_15m.queue_depth_max": "queue depth vs 15-min mean",
        "relative_to_15m.memory_average_mb": "memory vs 15-min mean",
        "dependency.upstream.latency_delta_ms": "caller latency change",
        "dependency.downstream.latency_delta_ms": "callee latency change",
        "time.hour_sin": "hour of day (sin)",
        "time.hour_cos": "hour of day (cos)",
        "error_rate": "error rate",
        "failed_task_count": "failed tasks",
    },
}


def metric(name: str, lang: str) -> str:
    return METRIC_LABELS[lang].get(name, name)


def score(value: float | None, lang: str) -> str:
    if value is None:
        return "—"
    text = f"{value:.3f}"
    return text.replace(".", ",") if lang == "tr" else text


def count(value: int, lang: str) -> str:
    text = f"{value:,}"
    return text.replace(",", ".") if lang == "tr" else text


def percent(value: float | None, lang: str) -> str:
    if value is None:
        return "—"
    if lang == "tr":
        return "%" + f"{value * 100:.1f}".replace(".", ",")
    return f"{value:.1%}"


def rate(hits: int | None, total: int | None, lang: str) -> str:
    if hits is None or not total:
        return "—"
    return f"{hits}/{count(total, lang)} ({percent(hits / total, lang)})"


def span(values: list[int]) -> str:
    if not values:
        return "—"
    low, high = min(values), max(values)
    return str(low) if low == high else f"{low}-{high}"
