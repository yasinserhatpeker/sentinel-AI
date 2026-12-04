import type { IncidentDetail, IncidentSummary } from "./types";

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
  if (degraded && calm) parts.push(`Diğer ${calm} servis sakin.`);
  if (silent && silent < total) parts.push(`${silent} servisten ölçüm gelmiyor.`);
  if (deviations) parts.push(`Son bir saatte ${deviations} dakikayı normalden ayrı buldum.`);
  else if (!degraded) parts.push("Son bir saatte normalden ayrılan bir dakika görmedim.");
  return parts.join(" ");
}

/** Sentinel's sentence on a service page; rule-based from overview status and flagged minutes. */
export function serviceSentence(input: { status: "healthy" | "degraded" | "unknown" | null; flagged: number; rangeLabel: string }): string {
  const { status, flagged, rangeLabel } = input;
  const minutes = flagged ? `${rangeLabel} ${flagged} dakikayı normalden ayrı buldum.` : `${rangeLabel} normalden ayrılan bir dakika görmedim.`;
  if (status === "unknown") return `Bu servisten şu an ölçüm gelmiyor. ${minutes}`;
  if (status === "degraded") return `Şu an her zamankinden farklı davranıyor. ${minutes}`;
  if (status === "healthy") return `Şu an sakin. ${minutes}`;
  return minutes;
}
