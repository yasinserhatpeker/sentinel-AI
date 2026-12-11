import { activeEnvironment } from "../api/workspace-context";
import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { createFaultExperiment, getFaultExperiments, repeatFaultExperiment, stopFaultExperiment } from "../experiments/service";
import { activeFaults } from "../experiments/state";
import type { FaultExperiment } from "../experiments/types";
import { useOverviewStore } from "./overview";
import { createLatestGate, errorCode } from "./request-state";
import { rangeWindow, useScopeStore } from "./scope";
import { useSessionStore } from "./session";

export const useExperimentsStore = defineStore("experiments", () => {
  const session = useSessionStore();
  const scope = useScopeStore();
  const overview = useOverviewStore();
  const list = ref<FaultExperiment[]>([]);
  const loaded = ref(false);
  const loading = ref(false);
  const error = ref("");
  const clock = ref(Date.now());
  const gate = createLatestGate();

  const blocking = computed(() => activeFaults(list.value, clock.value)[0] ?? null);

  async function load() {
    if (!scope.selectedService) return;
    const ticket = gate.next();
    loading.value = true;
    error.value = "";
    try {
      const result = (await session.withFreshAccess((token) => getFaultExperiments(token, { environment: activeEnvironment(), service: scope.selectedService, ...rangeWindow(scope.analysisRange), limit: "200" }))).results;
      if (gate.isCurrent(ticket)) list.value = result;
    } catch (cause) {
      if (!gate.isCurrent(ticket)) return;
      list.value = [];
      error.value = errorCode(cause);
    } finally {
      if (gate.isCurrent(ticket)) {
        loaded.value = true;
        loading.value = false;
      }
    }
  }

  async function mutate(action: (token: string) => Promise<unknown>, refreshOverview: boolean) {
    loading.value = true;
    error.value = "";
    try {
      await session.withFreshAccess(action);
      await load();
      if (refreshOverview) await overview.load();
    } catch (cause) {
      error.value = errorCode(cause);
      loading.value = false;
    }
  }

  const create = (body: object) => mutate((token) => createFaultExperiment(token, body), true);
  const stop = (id: string) => mutate((token) => stopFaultExperiment(token, id), true);
  const repeat = (id: string) => mutate((token) => repeatFaultExperiment(token, id), false);

  return { list, loaded, loading, error, clock, blocking, load, create, stop, repeat };
});
