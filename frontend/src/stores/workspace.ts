import { defineStore } from "pinia";
import { computed, ref } from "vue";

import type { CurrentWorkspace, WorkspaceSummary } from "../workspace/types";
import { getCurrentWorkspace, getWorkspaces } from "../workspace/service";
import { selectedWorkspace, setActiveEnvironment, setSelectedWorkspace } from "../workspace-context";
import { useSessionStore } from "./session";

/** The workspace every dashboard query reads; the superuser may switch between all of them. */
export const useWorkspaceStore = defineStore("workspace", () => {
  const session = useSessionStore();
  const current = ref<CurrentWorkspace | null>(null);
  const available = ref<WorkspaceSummary[]>([]);
  const ready = ref(false);
  const failed = ref(false);
  let pending: Promise<void> | null = null;

  const isSuperuser = computed(() => current.value?.role === "superuser");
  const canManageKeys = computed(() => current.value?.role === "superuser" || current.value?.role === "owner");
  const environment = computed(() => current.value?.default_environment ?? "local");
  const hasServices = computed(() => (current.value?.service_count ?? 0) > 0);

  async function fetchCurrent() {
    const workspace = await session.withFreshAccess((token) => getCurrentWorkspace(token));
    current.value = workspace;
    setActiveEnvironment(workspace.default_environment);
    if (workspace.role !== "superuser") setSelectedWorkspace("");
  }

  function load(): Promise<void> {
    if (ready.value) return Promise.resolve();
    pending ??= (async () => {
      try {
        try {
          await fetchCurrent();
        } catch {
          // A remembered workspace that no longer exists falls back to the default.
          if (!selectedWorkspace()) throw new Error("workspace_unavailable");
          setSelectedWorkspace("");
          await fetchCurrent();
        }
        if (current.value?.role === "superuser") {
          available.value = (await session.withFreshAccess((token) => getWorkspaces(token)).catch(() => ({ results: [] }))).results;
        }
        failed.value = false;
      } catch {
        failed.value = true;
      } finally {
        ready.value = true;
        pending = null;
      }
    })();
    return pending;
  }

  /** Refreshes plan usage after keys or services change, without a page reload. */
  async function refresh() {
    await fetchCurrent().catch(() => undefined);
  }

  /** Switching reloads the dashboard so no store keeps the previous workspace's data. */
  function select(slug: string) {
    if (!isSuperuser.value || slug === current.value?.slug) return;
    setSelectedWorkspace(slug === "demo" ? "" : slug);
    window.location.assign("/genel-durum");
  }

  function reset() {
    current.value = null;
    available.value = [];
    ready.value = false;
    setSelectedWorkspace("");
    setActiveEnvironment("local");
  }

  return { current, available, ready, failed, isSuperuser, canManageKeys, environment, hasServices, load, refresh, select, reset };
});
