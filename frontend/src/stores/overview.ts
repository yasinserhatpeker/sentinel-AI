import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { getSystemOverview } from "../telemetry/service";
import type { SystemOverviewResponse } from "../telemetry/types";
import { createLatestGate, errorCode, type RequestStatus } from "./request-state";
import { useSessionStore } from "./session";

export const useOverviewStore = defineStore("overview", () => {
  const session = useSessionStore();
  const data = ref<SystemOverviewResponse | null>(null);
  const loading = ref(false);
  const error = ref("");
  const gate = createLatestGate();

  const status = computed<RequestStatus>(() => {
    if (loading.value && !data.value) return "loading";
    if (error.value) return "error";
    if (!data.value) return loading.value ? "loading" : "idle";
    if (!data.value.services.length) return "empty";
    return data.value.unknown_service_count > 0 ? "partial" : "ready";
  });

  async function load() {
    const ticket = gate.next();
    loading.value = true;
    error.value = "";
    try {
      const result = await session.withFreshAccess((token) => getSystemOverview(token));
      if (gate.isCurrent(ticket)) data.value = result;
    } catch (cause) {
      if (!gate.isCurrent(ticket)) return;
      data.value = null;
      error.value = errorCode(cause);
    } finally {
      if (gate.isCurrent(ticket)) loading.value = false;
    }
  }

  return { data, loading, error, status, load };
});
