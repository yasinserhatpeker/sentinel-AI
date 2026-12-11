import { defineStore } from "pinia";
import { ref } from "vue";

import { getServiceMap } from "../workspace/service";
import { useSessionStore } from "./session";

/**
 * The project's declared service map (descriptions and dependencies). The dashboard names no
 * monitored system itself; a service without an entry simply has no description.
 */
export const useServiceMapStore = defineStore("service-map", () => {
  const session = useSessionStore();
  const descriptions = ref<Record<string, string>>({});
  let pending: Promise<void> | null = null;
  let loaded = false;

  function load(): Promise<void> {
    if (loaded) return Promise.resolve();
    pending ??= (async () => {
      try {
        const result = await session.withFreshAccess((token) => getServiceMap(token));
        descriptions.value = Object.fromEntries(result.services.filter((item) => item.description).map((item) => [item.service, item.description]));
        loaded = true;
      } catch {
        // Descriptions are optional; the pages work without them.
      } finally {
        pending = null;
      }
    })();
    return pending;
  }

  function description(service: string): string | null {
    return descriptions.value[service] ?? null;
  }

  return { descriptions, load, description };
});
