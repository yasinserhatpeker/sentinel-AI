import type { IncidentSummary, Severity } from "./types";

/* Filter bar and bulk actions for the Olaylar list (spec dashboard-ui-refresh, AC11). Pure, so the
   view and the tests share one rule. */

export interface IncidentFilters { service: string; severity: "all" | Severity }
export const NO_FILTERS: IncidentFilters = { service: "*", severity: "all" };

/** Services named by any incident, sorted, for the service filter. */
export function incidentServices(list: IncidentSummary[]): string[] {
  return [...new Set(list.flatMap((item) => [item.root_service, ...item.services]))].sort((a, b) => a.localeCompare(b));
}

/** Incidents that touch the chosen service and have the chosen severity. */
export function applyFilters(list: IncidentSummary[], filters: IncidentFilters): IncidentSummary[] {
  return list.filter((item) => (filters.service === "*" || item.root_service === filters.service || item.services.includes(filters.service))
    && (filters.severity === "all" || item.severity === filters.severity));
}

/** Of the checked incidents, the ones a bulk change can move: only open ones go to investigating; any unresolved one can be resolved. */
export function bulkTargets(list: IncidentSummary[], checked: Set<string>, status: "investigating" | "resolved"): IncidentSummary[] {
  return list.filter((item) => checked.has(item.id) && (status === "investigating" ? item.status === "open" : item.status !== "resolved"));
}
