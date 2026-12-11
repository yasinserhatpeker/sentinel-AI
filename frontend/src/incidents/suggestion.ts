import type { IncidentDetail, SuggestionResult } from "./types";

export interface Suggestion {
  /** What the reader sees: steps from the built-in finding or, when switched on, an external suggestion. */
  result: SuggestionResult | null;
  /** Changes when the shown steps change, so the reveal animation runs once per suggestion. */
  key: string;
  pending: boolean;
  failed: boolean;
  outdated: boolean;
  /** The "ask again" action exists only when external suggestions are switched on. */
  canAsk: boolean;
}

/** The built-in finding is always available; an external suggestion replaces it only when one is complete. */
export function incidentSuggestion(incident: IncidentDetail): Suggestion {
  const builtIn = incident.finding ?? null;
  const enabled = incident.analysis_enabled === true;
  const analysis = enabled ? incident.analysis : null;
  if (analysis?.status === "complete" && analysis.result) {
    return { result: analysis.result, key: analysis.id, pending: false, failed: false, outdated: !!analysis.outdated, canAsk: true };
  }
  return {
    result: builtIn,
    key: `finding-${incident.id}`,
    pending: analysis?.status === "pending",
    failed: analysis?.status === "failed",
    outdated: false,
    canAsk: enabled,
  };
}
