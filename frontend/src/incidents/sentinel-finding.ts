import { defineCopy, formatPercent, intlLocale } from "../i18n";
import type { IncidentDetail, IncidentSummary, Severity } from "./types";

const copy = defineCopy({
  tr: {
    levels: ["Hafif", "Belirgin", "Çok belirgin"],
    firstReading: (time: string) => `${time}, ilk ölçümde`,
    later: (time: string, minutes: number) => `${time}, ${minutes} dk sonra`,
    closed: (service: string) => `${service}: sapma kapandı`,
    ongoing: (service: string, strong: boolean, spread: number) => `${service}: ${strong ? "belirgin sapma" : "sapma"} sürüyor${spread ? `, ${spread} servise yayıldı` : ""}`,
    status: { open: "Açık", investigating: "İncelemede", resolved: "Çözüldü" } as Record<IncidentSummary["status"], string>,
    all: "Tümü",
    rows: {
      latency_p95_ms: "Yanıt süresi (p95)", error_rate: "Hata oranı", request_count: "İstek sayısı", cpu_average: "İşlemci",
      memory_average_mb: "Bellek", db_query_p95_ms: "Sorgu süresi (p95)", queue_depth_max: "Kuyrukta bekleyen",
      queue_oldest_age_max_seconds: "En eski iş", failed_task_count: "Başarısız iş",
    } as Record<string, string>,
    seconds: " sn",
    times: (ratio: string) => `${ratio} kat`,
    fell: "düştü",
    same: "aynı",
  },
  en: {
    levels: ["Slight", "Clear", "Very clear"],
    firstReading: (time: string) => `${time}, at the first reading`,
    later: (time: string, minutes: number) => `${time}, ${minutes} min later`,
    closed: (service: string) => `${service}: deviation over`,
    ongoing: (service: string, strong: boolean, spread: number) => `${service}: ${strong ? "clear deviation" : "deviation"} ongoing${spread ? `, spread to ${spread === 1 ? "1 service" : `${spread} services`}` : ""}`,
    status: { open: "Open", investigating: "Investigating", resolved: "Resolved" },
    all: "All",
    rows: {
      latency_p95_ms: "Response time (p95)", error_rate: "Error rate", request_count: "Requests", cpu_average: "CPU",
      memory_average_mb: "Memory", db_query_p95_ms: "Query time (p95)", queue_depth_max: "Waiting in queue",
      queue_oldest_age_max_seconds: "Oldest job", failed_task_count: "Failed jobs",
    },
    seconds: " s",
    times: (ratio: string) => `${ratio}×`,
    fell: "lower",
    same: "same",
  },
});

export interface DeviationLevel { step: 1 | 2 | 3; label: string }

/** Decision severity → three-step level: critical 3, warning 2, anything else 1. */
export function deviationLevel(severities: Severity[]): DeviationLevel {
  const [slight, clear, strong] = copy().levels as [string, string, string];
  if (severities.includes("critical")) return { step: 3, label: strong };
  if (severities.includes("warning")) return { step: 2, label: clear };
  return { step: 1, label: slight };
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

const time = (value: string) => new Date(value).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });

/** First decision time relative to the incident start, in operator words. */
export function detectedAt(incident: IncidentDetail): string {
  const first = [...incident.anomalies].sort((a, b) => Date.parse(a.window_start) - Date.parse(b.window_start))[0];
  if (!first) return time(incident.started_at);
  const lag = Math.round((Date.parse(first.window_start) - Date.parse(incident.started_at)) / 60_000);
  return lag <= 0 ? copy().firstReading(time(first.window_start)) : copy().later(time(first.window_start), lag);
}

/** Short list title, e.g. "checkout-api: sapma sürüyor". */
export function incidentShortTitle(incident: IncidentSummary): string {
  if (incident.status === "resolved") return copy().closed(incident.root_service);
  return copy().ongoing(incident.root_service, incident.severity === "critical", Math.max(0, incident.services.length - 1));
}

export const statusLabel = (status: IncidentSummary["status"]): string => copy().status[status];

export type IncidentTab = "all" | IncidentSummary["status"];
export const incidentTabs = (): Array<{ value: IncidentTab; label: string }> => [
  { value: "all", label: copy().all },
  ...(["open", "investigating", "resolved"] as const).map((value) => ({ value, label: copy().status[value] })),
];

export function filterIncidents(list: IncidentSummary[], tab: IncidentTab): IncidentSummary[] {
  return tab === "all" ? list : list.filter((item) => item.status === tab);
}

/** The tab the list opens on: "open" while it holds the selected incident (or nothing is selected), otherwise "all". */
export function startingTab(list: IncidentSummary[], selectedId: string | null): IncidentTab {
  const open = filterIncidents(list, "open");
  if (!open.length) return "all";
  if (selectedId && list.some((item) => item.id === selectedId) && !open.some((item) => item.id === selectedId)) return "all";
  return "open";
}

/** Incidents that started within `hours` stay on top. Older ones go to a collapsed group. Order is kept. */
export function splitByAge(list: IncidentSummary[], now = Date.now(), hours = 24): { recent: IncidentSummary[]; older: IncidentSummary[] } {
  const cutoff = now - hours * 3_600_000;
  const recent: IncidentSummary[] = [];
  const older: IncidentSummary[] = [];
  for (const item of list) (Date.parse(item.started_at) >= cutoff ? recent : older).push(item);
  return { recent, older };
}

const METRIC_ROWS: Array<{ key: string; unit: string; digits: number; scale?: number }> = [
  { key: "latency_p95_ms", unit: " ms", digits: 0 },
  { key: "error_rate", unit: "%", digits: 1, scale: 100 },
  { key: "request_count", unit: "", digits: 0 },
  { key: "cpu_average", unit: "%", digits: 0 },
  { key: "memory_average_mb", unit: " MB", digits: 0 },
  { key: "db_query_p95_ms", unit: " ms", digits: 0 },
  { key: "queue_depth_max", unit: "", digits: 0 },
  { key: "queue_oldest_age_max_seconds", unit: "seconds", digits: 0 },
  { key: "failed_task_count", unit: "", digits: 0 },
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

const format = (value: number, unit: string, digits: number) => (unit === "%"
  ? formatPercent(value, digits)
  : `${value.toLocaleString(intlLocale(), { maximumFractionDigits: digits, minimumFractionDigits: 0 })}${unit === "seconds" ? copy().seconds : unit}`);

/**
 * Plain evidence rows. "Şimdi" is the root service's first decision metric; "Normalde" is
 * the supplied baseline (see BASELINE_SOURCES). Without a baseline, "Normalde" and
 * "Değişim" show "—": rows never invent one.
 */
export function evidenceRows(incident: IncidentDetail, baselines: Record<string, number | null> = {}): EvidenceRow[] {
  const root = incident.context.decisions.find((item) => item.service === incident.root_service) ?? incident.context.decisions[0];
  if (!root) return [];
  const seen = new Set<string>();
  return METRIC_ROWS.flatMap((item) => {
    const row = { ...item, label: copy().rows[item.key] ?? item.key };
    const raw = root.metrics[row.key];
    if (raw === undefined || raw === null || seen.has(row.label)) return [];
    seen.add(row.label);
    const scale = row.scale ?? 1;
    const baseline = baselines[row.key] ?? null;
    const now = format(raw * scale, row.unit, row.digits);
    if (baseline === null || baseline === undefined) return [{ key: row.key, label: row.label, now, normal: "—", change: "—", rising: false }];
    const normal = format(baseline * scale, row.unit, row.digits);
    // When both values round to the same text, a "1,5 kat" next to them would contradict what the reader sees.
    const ratio = baseline > 0 && now !== normal ? raw / baseline : baseline > 0 ? 1 : null;
    const change = ratio === null ? "—" : ratio >= 1.15 ? copy().times(ratio.toLocaleString(intlLocale(), { maximumFractionDigits: 1 })) : ratio <= 0.85 ? copy().fell : copy().same;
    return [{ key: row.key, label: row.label, now, normal, change, rising: ratio !== null && ratio >= 1.15 }];
  });
}
