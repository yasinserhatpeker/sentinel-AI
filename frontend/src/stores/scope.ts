import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { demoServiceNames } from "../experiments/demo-activity";
import { defineCopy } from "../i18n";
import { getServices } from "../telemetry/service";
import { useSessionStore } from "./session";
import { useWorkspaceStore } from "./workspace";

export type TimeRange = "1h" | "6h" | "24h";

const rangeCopy = defineCopy({
  tr: { "1h": "Son 1 saat", "6h": "Son 6 saat", "24h": "Son 24 saat" } as Record<TimeRange, string>,
  en: { "1h": "Last hour", "6h": "Last 6 hours", "24h": "Last 24 hours" },
});

export const rangeOptions: Array<{ readonly label: string; value: TimeRange }> = (["1h", "6h", "24h"] as const).map((value) => ({
  value,
  get label() { return rangeCopy()[value]; },
}));

export function rangeWindow(range: TimeRange, now = new Date()) {
  const hours = Number.parseInt(range, 10);
  return { start: new Date(now.getTime() - hours * 60 * 60 * 1000).toISOString(), end: now.toISOString() };
}

/** Environment, service and time scope shared by every dashboard view. */
export const useScopeStore = defineStore("scope", () => {
  const session = useSessionStore();
  const workspace = useWorkspaceStore();
  const environment = computed(() => workspace.environment);
  const isDemo = computed(() => workspace.current?.is_demo ?? true);
  const services = ref<string[]>([]);
  const loaded = ref(false);
  const selectedService = ref("");
  const serviceRange = ref<TimeRange>("1h");
  const analysisRange = ref<TimeRange>("24h");
  let pending: Promise<void> | null = null;

  const serviceOptions = computed(() =>
    (services.value.length || !isDemo.value ? services.value : [...demoServiceNames]).map((service) => ({ label: service, value: service })),
  );

  function loadServices(): Promise<void> {
    if (loaded.value) return Promise.resolve();
    pending ??= (async () => {
      try {
        const discovered = await session.withFreshAccess((token) => getServices(token, environment.value));
        services.value = discovered.services;
        if (!selectedService.value) selectedService.value = discovered.services[0] ?? (isDemo.value ? "orders-api" : "");
        loaded.value = true;
      } catch {
        if (!selectedService.value && isDemo.value) selectedService.value = "orders-api";
      } finally {
        pending = null;
      }
    })();
    return pending;
  }

  function reset() {
    services.value = [];
    loaded.value = false;
    selectedService.value = "";
  }

  return { environment, services, loaded, selectedService, serviceRange, analysisRange, serviceOptions, loadServices, reset };
});
