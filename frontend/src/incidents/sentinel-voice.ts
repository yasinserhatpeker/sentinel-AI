import { defineCopy } from "../i18n";
import type { IncidentDetail, IncidentSummary } from "./types";

const copy = defineCopy({
  tr: {
    othersCalm: (count: number) => `Diğer ${count} servis normal çalışıyor.`,
    silent: (count: number) => `${count} servisten ölçüm gelmiyor.`,
    deviations: (count: number, range = "Son bir saatte") => `${range} ${count} dakika sapma görüldü.`,
    noDeviations: (range = "Son bir saatte") => `${range} sapma görülmedi.`,
    flagged: (range: string, count: number) => `${range} ${count} dakika sapma görüldü.`,
    clean: (range: string) => `${range} sapma görülmedi.`,
    unknown: "Bu servisten şu an ölçüm gelmiyor.",
    degraded: "Şu an her zamankinden farklı davranıyor.",
    settled: "Sapma işareti sürüyor, ama ölçümler şu an normal aralıkta.",
    healthy: "Şu an normal çalışıyor.",
    recovering: "Ölçümler normale döndü ama bu servisteki olay hâlâ açık.",
    aboveUsual: (names: string) => `${names} şu an normal aralığın üstünde, ama sapma sayacak kadar değil.`,
    aboveNow: (names: string) => `${names} şu an normal aralığın üstünde.`,
    and: "ve",
  },
  en: {
    othersCalm: (count: number) => (count === 1 ? "The other service is working normally." : `The other ${count} services are working normally.`),
    silent: (count: number) => (count === 1 ? "1 service isn't sending measurements." : `${count} services aren't sending measurements.`),
    deviations: (count: number, range = "In the last hour") => `${range}, ${count === 1 ? "1 minute" : `${count} minutes`} of deviation.`,
    noDeviations: (range = "In the last hour") => `${range}, no deviations.`,
    flagged: (range: string, count: number) => `${range}, ${count === 1 ? "1 minute" : `${count} minutes`} of deviation.`,
    clean: (range: string) => `${range}, no deviations.`,
    unknown: "This service isn't sending measurements right now.",
    degraded: "It's behaving differently than usual right now.",
    settled: "Still marked as deviating, but the measurements are back in the usual range.",
    healthy: "Working normally right now.",
    recovering: "The measurements are back to normal, but the incident on this service is still open.",
    aboveUsual: (names: string) => `${names} is above the usual range right now, but not enough to count as a deviation.`,
    aboveNow: (names: string) => `${names} is above the usual range right now.`,
    and: "and",
  },
});

const priority: Record<IncidentSummary["status"], number> = { open: 0, investigating: 1, resolved: 2 };

/** The incident the overview talks about: the first unresolved one in list order (open before investigating). */
export function leadIncident(list: IncidentSummary[]): IncidentSummary | null {
  return [...list]
    .filter((item) => item.status !== "resolved")
    .sort((a, b) => priority[a.status] - priority[b.status] || Date.parse(b.last_seen_at) - Date.parse(a.last_seen_at))[0] ?? null;
}

/**
 * Overview "Önerisi": only when the lead incident's latest analysis is complete, and
 * then that analysis's first next step verbatim. Never anything else from the result.
 */
export function overviewSuggestion(lead: IncidentSummary | null, detail: IncidentDetail | null): string | null {
  if (!lead || lead.analysis_status !== "complete") return null;
  if (!detail || detail.id !== lead.id || detail.analysis?.status !== "complete") return null;
  return detail.analysis.result?.next_steps[0] ?? null;
}

/** Context line under the Sentinel sentence; rule-based, never an LLM. */
export function overviewContext(input: { degraded: number; silent: number; total: number; deviations: number; range?: string }): string {
  const { degraded, silent, total, deviations, range } = input;
  if (!total) return "";
  const calm = total - degraded - silent;
  const parts: string[] = [];
  if (degraded && calm) parts.push(copy().othersCalm(calm));
  if (silent && silent < total) parts.push(copy().silent(silent));
  if (deviations) parts.push(copy().deviations(deviations, range));
  else if (!degraded) parts.push(copy().noDeviations(range));
  return parts.join(" ");
}

function joinNames(names: string[]): string {
  const text = names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} ${copy().and} ${names.at(-1)}`;
  return text.charAt(0).toLocaleUpperCase() + text.slice(1);
}

/** Sentinel's sentence on a service page; rule-based from overview status and flagged minutes. */
export function serviceSentence(input: { status: "healthy" | "degraded" | "recovering" | "unknown" | null; flagged: number; rangeLabel: string; aboveUsual?: string[] }): string {
  const { status, flagged, rangeLabel } = input;
  const aboveUsual = input.aboveUsual ?? [];
  const minutes = flagged ? copy().flagged(rangeLabel, flagged) : copy().clean(rangeLabel);
  if (status === "unknown") return `${copy().unknown} ${minutes}`;
  if (status === "recovering") return `${copy().recovering} ${minutes}`;
  // aboveUsual is only passed once the charts loaded; with none above range, "right now" would contradict them.
  if (status === "degraded") return `${input.aboveUsual && !aboveUsual.length ? copy().settled : copy().degraded} ${minutes}`;
  // A chart above its normal range must not sit under "calm": say so, and that it was not a deviation.
  if (status === "healthy" && aboveUsual.length) return `${(flagged ? copy().aboveNow : copy().aboveUsual)(joinNames(aboveUsual))} ${minutes}`;
  if (status === "healthy") return `${copy().healthy} ${minutes}`;
  return minutes;
}
