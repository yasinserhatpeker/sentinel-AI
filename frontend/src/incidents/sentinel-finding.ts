import { defineCopy, formatPercent, intlLocale } from "../i18n";
import type { IncidentDetail, IncidentSummary, MetricDeviation, Severity } from "./types";

const copy = defineCopy({
  tr: {
    levels: ["Hafif", "Belirgin", "Çok belirgin"],
    firstReading: (time: string) => `${time}, ilk ölçümde`,
    later: (time: string, minutes: number) => `${time}, ${minutes} dk sonra`,
    closed: (service: string) => `${service} servisinde sapma kapandı`,
    ongoing: (service: string, strong: boolean, spread: number) => `${service} servisinde ${strong ? "belirgin sapma" : "sapma"} sürüyor${spread ? `, ${spread} servise yayıldı` : ""}`,
    status: { open: "Açık", investigating: "İncelemede", resolved: "Çözüldü" } as Record<IncidentSummary["status"], string>,
    all: "Tümü",
    rows: {
      latency_p95_ms: "Yanıt süresi", error_rate: "Hata oranı", request_count: "İstek sayısı", cpu_average: "İşlemci",
      memory_average_mb: "Bellek", db_query_p95_ms: "Sorgu süresi", queue_depth_max: "Kuyrukta bekleyen",
      queue_oldest_age_max_seconds: "En eski iş", failed_task_count: "Başarısız iş",
    } as Record<string, string>,
    seconds: " sn",
    times: (ratio: string) => `${ratio} kat`,
    fell: "düştü",
    fromZero: "0'dan yükseldi",
    reason: (critical: boolean, label: string, ratio: string | null) => `${label} ${ratio === null ? "0'dan yükseldiği" : `normalin ${ratio} katına çıktığı`} için ${critical ? "kritik" : "uyarı"} düzeyinde.`,
    same: "aynı",
  },
  en: {
    levels: ["Slight", "Clear", "Very clear"],
    firstReading: (time: string) => `${time}, at the first reading`,
    later: (time: string, minutes: number) => `${time}, ${minutes} min later`,
    closed: (service: string) => `Deviation over on ${service}`,
    ongoing: (service: string, strong: boolean, spread: number) => `${strong ? "Clear deviation" : "Deviation"} ongoing on ${service}${spread ? `, spread to ${spread === 1 ? "1 service" : `${spread} services`}` : ""}`,
    status: { open: "Open", investigating: "Investigating", resolved: "Resolved" },
    all: "All",
    rows: {
      latency_p95_ms: "Response time", error_rate: "Error rate", request_count: "Requests", cpu_average: "CPU",
      memory_average_mb: "Memory", db_query_p95_ms: "Query time", queue_depth_max: "Waiting in queue",
      queue_oldest_age_max_seconds: "Oldest job", failed_task_count: "Failed jobs",
    },
    seconds: " s",
    times: (ratio: string) => `${ratio}×`,
    fell: "lower",
    fromZero: "up from 0",
    reason: (critical: boolean, label: string, ratio: string | null) => `${critical ? "Critical" : "Warning"} because ${label.toLocaleLowerCase("en")} ${ratio === null ? "rose from 0" : `reached ${ratio}× its normal`}.`,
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

export interface EvidenceRow { key: string; label: string; now: string; normal: string; change: string; rising: boolean; ratio?: number | null; fromZero?: boolean }

const format = (value: number, unit: string, digits: number) => (unit === "%"
  ? formatPercent(value, digits)
  : `${value.toLocaleString(intlLocale(), { maximumFractionDigits: digits, minimumFractionDigits: 0 })}${unit === "seconds" ? copy().seconds : unit}`);

const fromZero = (row: MetricDeviation) => row.normal === 0 && row.value > 0;
// Same order as the server's finding: a signal that left zero, then the largest change, then the score.
const leadOrder = (a: MetricDeviation, b: MetricDeviation) => Number(fromZero(b)) - Number(fromZero(a))
  || (b.change ?? 0) - (a.change ?? 0) || Math.abs(b.score ?? 0) - Math.abs(a.score ?? 0) || a.metric.localeCompare(b.metric);

/**
 * Evidence rows for the root service, from the deviations the server measured against the
 * service's normal windows (spec incident-signal-consistency). Only harmful, meaningful changes
 * are listed, so a value that improved never reads as evidence and no row shows "—".
 */
export function evidenceRows(incident: IncidentDetail): EvidenceRow[] {
  const best = new Map<string, MetricDeviation>();
  for (const decision of incident.context.decisions) {
    if (decision.service !== incident.root_service) continue;
    for (const row of decision.deviations ?? []) {
      if (row.normal === null) continue;
      const current = best.get(row.metric);
      if (!current || leadOrder(row, current) < 0) best.set(row.metric, row);
    }
  }
  return [...best.values()].sort(leadOrder).flatMap((row) => {
    const meta = METRIC_ROWS.find((item) => item.key === row.metric);
    if (!meta || row.normal === null) return [];
    const scale = meta.scale ?? 1;
    const ratio = row.normal > 0 ? row.value / row.normal : null;
    const change = fromZero(row) ? copy().fromZero
      : ratio === null ? "—"
      : ratio >= 1.15 ? copy().times(ratio.toLocaleString(intlLocale(), { maximumFractionDigits: 1 }))
      : ratio <= 0.85 ? copy().fell : copy().same;
    return [{
      key: row.metric, label: copy().rows[row.metric] ?? row.metric,
      now: format(row.value * scale, meta.unit, meta.digits), normal: format(row.normal * scale, meta.unit, meta.digits),
      change, rising: true, ratio, fromZero: fromZero(row),
    }];
  });
}

/** The root service's other readings at the start, without a comparison: they did not deviate or lack history. */
export function otherReadings(incident: IncidentDetail, shown: string[]): Array<{ key: string; label: string; now: string }> {
  const root = incident.context.decisions.find((item) => item.service === incident.root_service) ?? incident.context.decisions[0];
  if (!root) return [];
  return METRIC_ROWS.flatMap((meta) => {
    const raw = root.metrics[meta.key];
    if (raw === undefined || raw === null || shown.includes(meta.key)) return [];
    return [{ key: meta.key, label: copy().rows[meta.key] ?? meta.key, now: format(raw * (meta.scale ?? 1), meta.unit, meta.digits) }];
  });
}

/** One line on why the incident has its severity, from the strongest evidence row. Empty without one. */
export function severityReason(severity: IncidentSummary["severity"], lead: EvidenceRow | null): string {
  if (!lead) return "";
  if (lead.fromZero) return copy().reason(severity === "critical", lead.label, null);
  if (!lead.ratio || lead.ratio < 1.15) return "";
  return copy().reason(severity === "critical", lead.label, lead.ratio.toLocaleString(intlLocale(), { maximumFractionDigits: 1 }));
}
