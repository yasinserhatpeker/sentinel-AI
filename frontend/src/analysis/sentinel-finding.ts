import type { IncidentDetail, IncidentSummary, Severity } from "./types";

export interface DeviationLevel { step: 1 | 2 | 3; label: string }

/** Decision severity → three-step level: critical 3, warning 2, anything else 1. */
export function deviationLevel(severities: Severity[]): DeviationLevel {
  if (severities.includes("critical")) return { step: 3, label: "Çok belirgin" };
  if (severities.includes("warning")) return { step: 2, label: "Belirgin" };
  return { step: 1, label: "Hafif" };
}

/**
 * True when one minute was flagged by two or more different detectors; only then does
 * the finding say Sentinel looked from separate angles.
 */
export function detectorsAgree(anomalies: IncidentDetail["anomalies"]): boolean {
  const byMinute = new Map<string, Set<string>>();
  for (const item of anomalies) {
    const key = new Date(item.window_start).toISOString();
    const set = byMinute.get(key) ?? new Set<string>();
    set.add(item.detector_type);
    byMinute.set(key, set);
  }
  return [...byMinute.values()].some((set) => set.size > 1);
}

const time = (value: string) => new Date(value).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });

/** First decision time relative to the incident start, in operator words. */
export function detectedAt(incident: IncidentDetail): string {
  const first = [...incident.anomalies].sort((a, b) => Date.parse(a.window_start) - Date.parse(b.window_start))[0];
  if (!first) return time(incident.started_at);
  const lag = Math.round((Date.parse(first.window_start) - Date.parse(incident.started_at)) / 60_000);
  return lag <= 0 ? `${time(first.window_start)}, ilk ölçümde` : `${time(first.window_start)}, ${lag} dk sonra`;
}

/** Short list title, e.g. "payments-api: sapma sürüyor". */
export function incidentShortTitle(incident: IncidentSummary): string {
  if (incident.status === "resolved") return `${incident.root_service}: sapma kapandı`;
  const spread = incident.services.length > 1 ? `, ${incident.services.length - 1} servise yayıldı` : "";
  return `${incident.root_service}: ${incident.severity === "critical" ? "belirgin sapma" : "sapma"} sürüyor${spread}`;
}

export const STATUS_LABEL: Record<IncidentSummary["status"], string> = { open: "Açık", investigating: "İncelemede", resolved: "Çözüldü" };

export type IncidentTab = "all" | IncidentSummary["status"];
export const INCIDENT_TABS: Array<{ value: IncidentTab; label: string }> = [
  { value: "all", label: "Tümü" },
  { value: "open", label: "Açık" },
  { value: "investigating", label: "İncelemede" },
  { value: "resolved", label: "Çözüldü" },
];

export function filterIncidents(list: IncidentSummary[], tab: IncidentTab): IncidentSummary[] {
  return tab === "all" ? list : list.filter((item) => item.status === tab);
}

/** Incidents that started within `hours` stay on top. Older ones go to a collapsed group. Order is kept. */
export function splitByAge(list: IncidentSummary[], now = Date.now(), hours = 24): { recent: IncidentSummary[]; older: IncidentSummary[] } {
  const cutoff = now - hours * 3_600_000;
  const recent: IncidentSummary[] = [];
  const older: IncidentSummary[] = [];
  for (const item of list) (Date.parse(item.started_at) >= cutoff ? recent : older).push(item);
  return { recent, older };
}

const METRIC_ROWS: Array<{ key: string; label: string; unit: string; digits: number; scale?: number }> = [
  { key: "latency_p95_ms", label: "Yanıt süresi (p95)", unit: " ms", digits: 0 },
  { key: "error_rate", label: "Hata oranı", unit: "%", digits: 1, scale: 100 },
  { key: "request_count", label: "İstek sayısı", unit: "", digits: 0 },
  { key: "cpu_average", label: "İşlemci", unit: "%", digits: 0 },
  { key: "memory_average_mb", label: "Bellek", unit: " MB", digits: 0 },
  { key: "db_query_p95_ms", label: "Sorgu süresi (p95)", unit: " ms", digits: 0 },
  { key: "queue_depth_max", label: "Kuyrukta bekleyen", unit: "", digits: 0 },
  { key: "queue_oldest_age_max_seconds", label: "En eski iş", unit: " sn", digits: 0 },
  { key: "failed_task_count", label: "Başarısız iş", unit: "", digits: 0 },
];

/**
 * Feature fields whose "Normalde" value can be read from telemetry-series.v1 on the same
 * scale: the median of the hour before the incident. Others show "—" rather than a guess.
 */
export const BASELINE_SOURCES: Record<string, { metric: string; field: "p95" | "average" | "maximum" }> = {
  latency_p95_ms: { metric: "http.server.duration", field: "p95" },
  cpu_average: { metric: "runtime.cpu.usage", field: "average" },
  memory_average_mb: { metric: "runtime.memory.usage", field: "average" },
  db_query_p95_ms: { metric: "db.query.duration", field: "p95" },
  queue_depth_max: { metric: "queue.depth", field: "maximum" },
};

export function median(values: number[]): number | null {
  const sorted = values.filter((value) => Number.isFinite(value)).sort((a, b) => a - b);
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle]! : (sorted[middle - 1]! + sorted[middle]!) / 2;
}

export interface EvidenceRow { key: string; label: string; now: string; normal: string; change: string; rising: boolean }

const format = (value: number, unit: string, digits: number) =>
  `${value.toLocaleString("tr-TR", { maximumFractionDigits: digits, minimumFractionDigits: 0 })}${unit}`;

/**
 * Plain evidence rows. "Şimdi" is the root service's first decision metric; "Normalde" is
 * the supplied baseline (see BASELINE_SOURCES). Without a baseline, "Normalde" and
 * "Değişim" show "—": rows never invent one.
 */
export function evidenceRows(incident: IncidentDetail, baselines: Record<string, number | null> = {}): EvidenceRow[] {
  const root = incident.context.decisions.find((item) => item.service === incident.root_service) ?? incident.context.decisions[0];
  if (!root) return [];
  const seen = new Set<string>();
  return METRIC_ROWS.flatMap((row) => {
    const raw = root.metrics[row.key];
    if (raw === undefined || raw === null || seen.has(row.label)) return [];
    seen.add(row.label);
    const scale = row.scale ?? 1;
    const baseline = baselines[row.key] ?? null;
    const now = format(raw * scale, row.unit, row.digits);
    if (baseline === null || baseline === undefined) return [{ key: row.key, label: row.label, now, normal: "—", change: "—", rising: false }];
    const ratio = baseline > 0 ? raw / baseline : null;
    const change = ratio === null ? "—" : ratio >= 1.15 ? `${ratio.toLocaleString("tr-TR", { maximumFractionDigits: 1 })} kat` : ratio <= 0.85 ? "düştü" : "aynı";
    return [{ key: row.key, label: row.label, now, normal: format(baseline * scale, row.unit, row.digits), change, rising: ratio !== null && ratio >= 1.15 }];
  });
}
