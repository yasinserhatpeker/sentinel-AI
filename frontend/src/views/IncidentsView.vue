<script setup lang="ts">
import { defineCopy } from "../i18n";

const copy = defineCopy({
  tr: { notFound: "Bu olay bulunamadı.", closed: "Olay kapatıldı.", investigating: "Olay incelemeye alındı.", undo: "Geri al", undone: "Geri alındı, olay açık kaldı.", bulkDone: (count: number, status: string) => `${count} olay ${status === "resolved" ? "kapatıldı" : "incelemeye alındı"}.`, bulkFailed: (count: number) => `${count} olay değiştirilemedi, yeniden deneyin.`, ownerSet: (name: string) => `Olayın sahibi artık ${name}.`, ownerCleared: "Olayın sahibi kaldırıldı." },
  en: { notFound: "This incident wasn't found.", closed: "Incident closed.", investigating: "Incident moved to investigating.", undo: "Undo", undone: "Undone, the incident is still open.", bulkDone: (count: number, status: string) => `${count} ${count === 1 ? "incident" : "incidents"} ${status === "resolved" ? "closed" : "moved to investigating"}.`, bulkFailed: (count: number) => `${count} could not be changed, try again.`, ownerSet: (name: string) => `${name} now owns this incident.`, ownerCleared: "The incident no longer has an owner." },
});
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";

import IncidentWorkspace from "../components/dashboard/IncidentWorkspace.vue";
import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import { holdAction, UNDO_WINDOW_MS, type HeldAction } from "../incidents/held-action";
import { analysisErrorMessage } from "../incidents/labels";
import { ANALYSIS_WAIT_LONG_MS, analysisPollDelay } from "../incidents/retry";
import { useIncidentsStore } from "../stores/incidents";
import { useOverviewStore } from "../stores/overview";
import { useToastStore } from "../stores/toast";
import { useWorkspaceStore } from "../stores/workspace";

const route = useRoute();
const router = useRouter();
const incidents = useIncidentsStore();
const overview = useOverviewStore();
const incidentId = computed(() => (typeof route.params.id === "string" ? route.params.id : ""));
const initialLoading = computed(() => incidents.loading && !incidents.loaded);

const toasts = useToastStore();
const workspace = useWorkspaceStore();
let held: HeldAction | null = null;
let heldToast = 0;
const statusHeld = ref(false);

const errorText = (code: string) => (code === "not_found" || code === "incident_not_found" ? copy().notFound : `${analysisErrorMessage(code)}.`);

/** An action that failed reports once as a toast; load failures stay on the page. */
function reportActionError() {
  if (!incidents.error) return false;
  toasts.error(errorText(incidents.error));
  incidents.error = "";
  return true;
}

/** A held change goes out now (leaving the page or switching incidents never loses it). */
async function flushHeld() {
  const current = held;
  held = null;
  statusHeld.value = false;
  if (heldToast) { toasts.dismiss(heldToast); heldToast = 0; }
  if (current?.pending) await current.flush();
}

async function changeStatus(status: "investigating" | "resolved") {
  await flushHeld();
  if (status === "resolved") {
    await incidents.changeStatus("resolved");
    if (!reportActionError()) { toasts.success(copy().closed); void overview.load(); }
    return;
  }
  // "İncelemeye al" has no reverse transition on the server, so it waits for the undo window.
  statusHeld.value = true;
  const action = holdAction(async () => {
    statusHeld.value = false;
    held = null;
    heldToast = 0;
    await incidents.changeStatus("investigating");
    if (!reportActionError()) void overview.load();
  });
  held = action;
  heldToast = toasts.success(copy().investigating, { action: { label: copy().undo, run: undo }, durationMs: UNDO_WINDOW_MS });
}

function undo() {
  if (held?.cancel()) {
    held = null;
    heldToast = 0;
    statusHeld.value = false;
    toasts.info(copy().undone);
  }
}

// On a wide screen Olaylar opens the newest incident next to the list; on a narrow one the list
// comes first and the detail opens as a side panel only when a row is picked (AC10).
const narrowScreen = () => typeof window !== "undefined" && Boolean(window.matchMedia?.("(max-width: 1180px)").matches);
function openNewest() {
  if (incidents.list[0] && !narrowScreen()) void router.replace({ name: "incidents", params: { id: incidents.list[0].id } });
}

async function reload() {
  await incidents.loadList();
  if (incidentId.value) await incidents.open(incidentId.value);
  else openNewest();
}

async function setOwner(owner: "me" | number | null) {
  await flushHeld();
  await incidents.setOwner(owner);
  if (!reportActionError()) { toasts.success(owner === null ? copy().ownerCleared : copy().ownerSet(incidents.selected?.owner?.name ?? "")); void overview.load(); }
}

async function bulkStatus(ids: string[], status: "investigating" | "resolved") {
  await flushHeld();
  const { done, failed } = await incidents.changeStatusMany(ids, status);
  if (done) { toasts.success(copy().bulkDone(done, status)); void overview.load(); }
  if (failed) toasts.error(copy().bulkFailed(failed));
  reportActionError();
}

watch(incidentId, async (id) => {
  await flushHeld();
  if (id) { void incidents.open(id); return; }
  incidents.clearSelection();
  // Olaylar from the menu opens the newest incident, the same as a fresh visit (wide screens only).
  openNewest();
});
const missing = computed(() => (incidents.error && incidentId.value && incidents.selected?.id !== incidentId.value ? errorText(incidents.error) : ""));
onMounted(() => {
  incidents.serviceFilter = "*";
  void reload();
});
onBeforeRouteLeave(async () => { await flushHeld(); });
onBeforeUnmount(() => { void flushHeld(); });

async function analyze() {
  await incidents.requestAnalysis();
  reportActionError();
}

// While an analysis is pending, poll (slower while the provider is busy) until the backend's retry window has passed.
watch([() => incidents.selected?.id, () => incidents.selected?.analysis?.status], ([id, status], _previous, onCleanup) => {
  incidents.analysisWaitLong = false;
  if (!id || status !== "pending") return;
  let cancelled = false;
  const startedAt = Date.now();
  let timer: number | undefined;
  const poll = async () => {
    await incidents.poll(id);
    if (cancelled || incidents.selected?.id !== id || incidents.selected.analysis?.status !== "pending") {
      if (!cancelled && incidents.selected?.analysis?.status === "complete") void incidents.loadList();
      return;
    }
    if (Date.now() - startedAt >= ANALYSIS_WAIT_LONG_MS) { incidents.analysisWaitLong = true; return; }
    timer = window.setTimeout(poll, analysisPollDelay(incidents.selected.analysis));
  };
  timer = window.setTimeout(poll, analysisPollDelay(incidents.selected?.analysis ?? null));
  onCleanup(() => { cancelled = true; if (timer !== undefined) window.clearTimeout(timer); });
});
</script>

<template>
  <LoadingSkeleton v-if="initialLoading" variant="analysis" />
  <IncidentWorkspace
    v-else
    :incidents="incidents.list"
    :selected="incidents.selected"
    :busy="incidents.loading"
    :detail-loading="Boolean(incidentId) && incidents.selected?.id !== incidentId && !incidents.error"
    :missing="missing"
    :status-held="statusHeld"
    :can-change-status="workspace.can('incident.change_status')"
    :analysis-wait-long="incidents.analysisWaitLong"
    :trace-detail="incidents.traceDetail"
    :trace-loading="incidents.traceLoading"
    :trace-error="incidents.traceError"
    @inspect="(id) => router.push({ name: 'incidents', params: { id } })"
    @change-status="changeStatus"
    @analyze="analyze"
    @refresh-detail="incidentId && incidents.open(incidentId)"
    @inspect-trace="incidents.inspectTrace"
    @bulk-status="bulkStatus"
    @set-owner="setOwner"
    @close="router.push({ name: 'incidents' })"
  />
  <p v-if="incidents.error && !missing" class="dash-notice dash-notice--error" role="alert">{{ errorText(incidents.error) }}</p>
</template>
