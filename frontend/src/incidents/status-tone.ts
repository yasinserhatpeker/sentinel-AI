import type { PillTone } from "../components/dashboard/StatusPill.vue";
import type { IncidentSummary } from "./types";

/** Incident status and severity as pill tones (spec dashboard-ui-refresh → Status colours). */
export function incidentStatusTone(status: IncidentSummary["status"]): PillTone {
  if (status === "open") return "amber";
  if (status === "investigating") return "blue";
  return "green";
}

export function severityTone(severity: string): PillTone {
  return severity === "critical" ? "red" : "amber";
}
