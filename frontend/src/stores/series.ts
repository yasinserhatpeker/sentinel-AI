import { activeEnvironment } from "../api/workspace-context";
import { defineStore } from "pinia";
import { ref } from "vue";

import { getSeries } from "../telemetry/service";
import type { SeriesBucket, TelemetrySeriesResponse } from "../telemetry/types";
import { createLatestGate, errorCode } from "./request-state";
import { useSessionStore } from "./session";

/** Request-traffic series behind the overview rhythm band and the service cards. */
export const useSeriesStore = defineStore("series", () => {
  const session = useSessionStore();
  const data = ref<TelemetrySeriesResponse | null>(null);
  const loading = ref(false);
  const error = ref("");
  const gate = createLatestGate();

  async function load(options: { minutes?: number; bucket?: SeriesBucket; service?: string; metric?: string } = {}) {
    const ticket = gate.next();
    const end = new Date();
    const start = new Date(end.getTime() - (options.minutes ?? 60) * 60_000);
    loading.value = true;
    error.value = "";
    try {
      const result = await session.withFreshAccess((token) =>
        getSeries(token, { environment: activeEnvironment(), start: start.toISOString(), end: end.toISOString(), bucket: options.bucket ?? "1m", metric: options.metric, service: options.service }),
      );
      if (gate.isCurrent(ticket)) data.value = result;
    } catch (cause) {
      if (!gate.isCurrent(ticket)) return;
      data.value = null;
      error.value = errorCode(cause);
    } finally {
      if (gate.isCurrent(ticket)) loading.value = false;
    }
  }

  return { data, loading, error, load };
});
