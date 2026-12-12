import type { IncidentSummary, Severity } from "./types";

/* Filter bar and bulk actions for the Olaylar list (spec dashboard-ui-refresh, AC11). Pure, so the
   view and the tests share one rule. */

export type OwnerFilter = "any" | "me" | "none";
export interface IncidentFilters { service: string; severity: "all" | Exclude<Severity, "normal">; owner: OwnerFilter }
export const NO_FILTERS: IncidentFilters = { service: "*", severity: "all", owner: "any" };

/** Services named by any incident, sorted, for the service filter. */
export function incidentServices(list: IncidentSummary[]): string[] {
  return [...new Set(list.flatMap((item) => [item.root_service, ...item.services]))].sort((a, b) => a.localeCompare(b));
}

/** Incidents that touch the chosen service, have the chosen severity and match the owner choice ("me" needs the reader's id). */
export function applyFilters(list: IncidentSummary[], filters: IncidentFilters, myId: number | null = null): IncidentSummary[] {
  return list.filter((item) => (filters.service === "*" || item.root_service === filters.service || item.services.includes(filters.service))
    && (filters.severity === "all" || item.severity === filters.severity)
    && (filters.owner === "any" || (filters.owner === "none" ? !item.owner : item.owner?.id === myId && myId !== null)));
}

/** The stored shape of a saved view (spec dashboard-saved-views-and-ownership) from the list's filters and tab. */
export function viewFilter(filters: IncidentFilters, tab: "all" | IncidentSummary["status"]) {
  return { v: 1 as const, service: filters.service, severity: filters.severity, tab, owner: filters.owner };
}

/** True when two stored filters pick the same incidents. */
export function sameFilter(left: ReturnType<typeof viewFilter>, right: ReturnType<typeof viewFilter>): boolean {
  return left.service === right.service && left.severity === right.severity && left.tab === right.tab && left.owner === right.owner;
}

/** Of the checked incidents, the ones a bulk change can move: only open ones go to investigating; any unresolved one can be resolved. */
export function bulkTargets(list: IncidentSummary[], checked: Set<string>, status: "investigating" | "resolved"): IncidentSummary[] {
  return list.filter((item) => checked.has(item.id) && (status === "investigating" ? item.status === "open" : item.status !== "resolved"));
}
