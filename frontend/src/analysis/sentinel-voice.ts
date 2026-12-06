import { defineCopy } from "../i18n";
import type { IncidentDetail, IncidentSummary } from "./types";

const copy = defineCopy({
  tr: {
    othersCalm: (count: number) => `Diğer ${count} servis sakin.`,
    silent: (count: number) => `${count} servisten ölçüm gelmiyor.`,
    deviations: (count: number) => `Son bir saatte ${count} dakikada sapma gördüm.`,
    noDeviations: "Son bir saatte hiç sapma görmedim.",
    flagged: (range: string, count: number) => `${range} ${count} dakikada sapma gördüm.`,
    clean: (range: string) => `${range} hiç sapma görmedim.`,
    unknown: "Bu servisten şu an ölçüm gelmiyor.",
    degraded: "Şu an her zamankinden farklı davranıyor.",
    healthy: "Şu an sakin.",
    aboveUsual: (names: string) => `${names} şu an olağan aralığın üstünde, ama sapma sayacak kadar değil.`,
    aboveNow: (names: string) => `${names} şu an olağan aralığın üstünde.`,
    and: "ve",
  },
  en: {
    othersCalm: (count: number) => (count === 1 ? "The other service is calm." : `The other ${count} services are calm.`),
    silent: (count: number) => (count === 1 ? "1 service isn't sending measurements." : `${count} services aren't sending measurements.`),
    deviations: (count: number) => (count === 1 ? "I saw a deviation in 1 minute over the last hour." : `I saw deviations in ${count} minutes over the last hour.`),
    noDeviations: "I haven't seen any deviations in the last hour.",
    flagged: (range: string, count: number) => (count === 1 ? `${range}, I saw a deviation in 1 minute.` : `${range}, I saw deviations in ${count} minutes.`),
    clean: (range: string) => `${range}, I haven't seen any deviations.`,
    unknown: "This service isn't sending measurements right now.",
    degraded: "It's behaving differently than usual right now.",
    healthy: "It's calm right now.",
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
export function overviewContext(input: { degraded: number; silent: number; total: number; deviations: number }): string {
  const { degraded, silent, total, deviations } = input;
  if (!total) return "";
  const calm = total - degraded - silent;
  const parts: string[] = [];
  if (degraded && calm) parts.push(copy().othersCalm(calm));
  if (silent && silent < total) parts.push(copy().silent(silent));
  if (deviations) parts.push(copy().deviations(deviations));
  else if (!degraded) parts.push(copy().noDeviations);
  return parts.join(" ");
}

function joinNames(names: string[]): string {
  const text = names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} ${copy().and} ${names.at(-1)}`;
  return text.charAt(0).toLocaleUpperCase() + text.slice(1);
}

/** Sentinel's sentence on a service page; rule-based from overview status and flagged minutes. */
export function serviceSentence(input: { status: "healthy" | "degraded" | "unknown" | null; flagged: number; rangeLabel: string; aboveUsual?: string[] }): string {
  const { status, flagged, rangeLabel, aboveUsual = [] } = input;
  const minutes = flagged ? copy().flagged(rangeLabel, flagged) : copy().clean(rangeLabel);
  if (status === "unknown") return `${copy().unknown} ${minutes}`;
  if (status === "degraded") return `${copy().degraded} ${minutes}`;
  // A chart above its normal range must not sit under "calm": say so, and that it was not a deviation.
  if (status === "healthy" && aboveUsual.length) return `${(flagged ? copy().aboveNow : copy().aboveUsual)(joinNames(aboveUsual))} ${minutes}`;
  if (status === "healthy") return `${copy().healthy} ${minutes}`;
  return minutes;
}
