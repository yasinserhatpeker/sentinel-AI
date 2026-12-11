import { defineCopy } from "../i18n";
import { defineStore } from "pinia";
import { computed, ref } from "vue";

import type { AccountSummary, CurrentWorkspace, WorkspaceAction, WorkspaceSummary } from "../workspace/types";
import { atProjectLimit } from "../workspace/plan";
import { createProject, getCurrentWorkspace, getWorkspaces, renameProject, resetProject } from "../workspace/service";
import { selectedWorkspace, setActiveEnvironment, setSelectedWorkspace } from "../api/workspace-context";
import { useSessionStore } from "./session";

const createdCopy = defineCopy({
  tr: { created: (name: string) => `${name} projesi oluşturuldu. İlk anahtarınızı buradan oluşturun.` },
  en: { created: (name: string) => `${name} is ready. Create your first key here.` },
});
import { useToastStore } from "./toast";

/** The project every dashboard query reads; members switch between their own, the superuser between all. */
export const useWorkspaceStore = defineStore("workspace", () => {
  const session = useSessionStore();
  const current = ref<CurrentWorkspace | null>(null);
  const available = ref<WorkspaceSummary[]>([]);
  const account = ref<AccountSummary | null>(null);
  const ready = ref(false);
  const failed = ref(false);
  let pending: Promise<void> | null = null;

  const isSuperuser = computed(() => current.value?.role === "superuser");
  /** The server's rights for the selected project; the server enforces them, the dashboard only hides what it would refuse. */
  const can = (action: WorkspaceAction) => current.value?.permissions?.includes(action) ?? false;
  const canManageKeys = computed(() => can("key.manage"));
  /** Rename the selected project: never the demo. */
  const canRenameCurrent = computed(() => can("workspace.rename") && !current.value?.is_demo);
  /** Reset: owners and the superuser, never the demo. */
  const canResetCurrent = computed(() => can("workspace.reset") && !current.value?.is_demo);
  /** Rename from the list: owners, admins and the superuser, never the demo. */
  const canRename = (item: { slug: string; role: string }) => item.slug !== "demo" && (isSuperuser.value || item.role === "owner" || item.role === "admin");
  const environment = computed(() => current.value?.default_environment ?? "local");
  const hasServices = computed(() => (current.value?.service_count ?? 0) > 0);
  const projectLimitReached = computed(() => atProjectLimit(account.value));
  /** Free accounts that own a project see the upgrade offer; operators and the superuser do not. */
  const canUpgrade = computed(() => !isSuperuser.value && account.value?.plan === "free" && account.value.project_count > 0);

  async function fetchCurrent() {
    const workspace = await session.withFreshAccess((token) => getCurrentWorkspace(token));
    current.value = workspace;
    setActiveEnvironment(workspace.default_environment);
  }

  async function fetchAvailable() {
    const listed = await session.withFreshAccess((token) => getWorkspaces(token)).catch(() => ({ results: [], account: undefined }));
    available.value = listed.results;
    account.value = listed.account ?? null;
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
        await fetchAvailable();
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

  /** Switching reloads the dashboard so no store keeps the previous project's data. */
  function select(slug: string, path = "/genel-durum") {
    if (slug === current.value?.slug) return;
    setSelectedWorkspace(slug === "demo" ? "" : slug);
    window.location.assign(path);
  }

  /** A new project opens on the setup page, where its first key is created. */
  async function create(name: string) {
    const project = await session.withFreshAccess((token) => createProject(token, name));
    useToastStore().flash({ variant: "success", message: createdCopy().created(project.name) });
    select(project.slug, "/kurulum");
  }

  /** Renames the selected project, or another project in the list without switching to it. */
  async function rename(name: string, slug = current.value?.slug) {
    const other = slug !== undefined && slug !== current.value?.slug;
    const project = await session.withFreshAccess((token) => renameProject(token, name, other ? slug : undefined));
    if (!other) current.value = project;
    available.value = available.value.map((item) => (item.slug === project.slug ? { ...item, name: project.name } : item));
  }

  /** Revokes the project's keys and frees its service slots; stored data stays. */
  async function resetCurrent() {
    const result = await session.withFreshAccess((token) => resetProject(token));
    current.value = result;
    setActiveEnvironment(result.default_environment);
    await fetchAvailable();
    return result;
  }

  function reset() {
    current.value = null;
    available.value = [];
    account.value = null;
    ready.value = false;
    setSelectedWorkspace("");
    setActiveEnvironment("local");
  }

  return { current, available, account, can, canRename, canRenameCurrent, canResetCurrent, projectLimitReached, canUpgrade, ready, failed, isSuperuser, canManageKeys, environment, hasServices, load, refresh, select, create, rename, resetCurrent, reset };
});
