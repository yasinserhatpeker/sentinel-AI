import { activeEnvironment } from "../api/workspace-context";
import { ref, watch, type Ref } from "vue";

import { createLatestGate } from "../stores/request-state";
import { useSessionStore } from "../stores/session";
import { getSeries } from "../telemetry/service";
import { BASELINE_SOURCES, median } from "./sentinel-finding";
import type { IncidentDetail } from "./types";

/**
 * "Normalde" values for the evidence table: the median of each mappable metric over the
 * hour before the incident, from telemetry-series.v1. Missing data stays absent.
 */
export function useEvidenceBaselines(incident: Ref<IncidentDetail | null>) {
  const session = useSessionStore();
  const baselines = ref<Record<string, number | null>>({});
  const gate = createLatestGate();

  watch(() => incident.value?.id, async () => {
    const ticket = gate.next();
    baselines.value = {};
    const current = incident.value;
    if (!current) return;
    const root = current.context.decisions.find((item) => item.service === current.root_service) ?? current.context.decisions[0];
    if (!root) return;
    const end = Date.parse(current.started_at);
    const start = end - 60 * 60_000;
    const result: Record<string, number | null> = {};
    for (const [key, source] of Object.entries(BASELINE_SOURCES)) {
      if (root.metrics[key] === undefined) continue;
      try {
        const response = await session.withFreshAccess((token) => getSeries(token, {
          environment: activeEnvironment(), service: current.root_service, metric: source.metric,
          start: new Date(start).toISOString(), end: new Date(end).toISOString(), bucket: "5m",
        }));
        result[key] = median((response.series[0]?.points ?? []).flatMap((point) => (point[source.field] === null ? [] : [point[source.field] as number])));
      } catch {
        result[key] = null;
      }
      if (!gate.isCurrent(ticket)) return;
    }
    baselines.value = result;
  }, { immediate: true });

  return baselines;
}
