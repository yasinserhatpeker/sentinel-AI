<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";

import IncidentWorkspace from "../components/dashboard/IncidentWorkspace.vue";
import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import UndoToast from "../components/dashboard/UndoToast.vue";
import { holdAction, UNDO_WINDOW_MS, type HeldAction } from "../analysis/held-action";
import { analysisErrorMessage } from "../analysis/labels";
import { ANALYSIS_WAIT_LONG_MS, analysisPollDelay } from "../analysis/retry";
import { useIncidentsStore } from "../stores/incidents";
import { useOverviewStore } from "../stores/overview";

const route = useRoute();
const router = useRouter();
const incidents = useIncidentsStore();
const overview = useOverviewStore();
const incidentId = computed(() => (typeof route.params.id === "string" ? route.params.id : ""));
const initialLoading = computed(() => incidents.loading && !incidents.loaded);

const toast = ref("");
const toastUndoable = ref(false);
let toastTimer: number | undefined;
let held: HeldAction | null = null;
const statusHeld = ref(false);

function say(message: string, undoable: boolean) {
  window.clearTimeout(toastTimer);
  toast.value = message;
  toastUndoable.value = undoable;
  toastTimer = window.setTimeout(() => { toast.value = ""; }, UNDO_WINDOW_MS);
}

/** A held change goes out now (leaving the page or switching incidents never loses it). */
async function flushHeld() {
  const current = held;
  held = null;
  statusHeld.value = false;
  if (current?.pending) await current.flush();
}

async function changeStatus(status: "investigating" | "resolved") {
  await flushHeld();
  if (status === "resolved") {
    await incidents.changeStatus("resolved");
    if (!incidents.error) { say("Olay kapatıldı.", false); void overview.load(); }
    return;
  }
  // "İncelemeye al" has no reverse transition on the server, so it waits for the undo window.
  statusHeld.value = true;
  const action = holdAction(async () => {
    statusHeld.value = false;
    held = null;
    await incidents.changeStatus("investigating");
    void overview.load();
  });
  held = action;
  say("Olay incelemeye alındı.", true);
}

function undo() {
  if (held?.cancel()) {
    held = null;
    statusHeld.value = false;
    say("Geri alındı, olay açık kaldı.", false);
  }
}

async function reload() {
  await incidents.loadList();
  if (incidentId.value) await incidents.open(incidentId.value);
  else if (incidents.list[0]) void router.replace({ name: "incidents", params: { id: incidents.list[0].id } });
}

watch(incidentId, async (id) => {
  await flushHeld();
  if (id) void incidents.open(id);
  else incidents.clearSelection();
});
onMounted(() => {
  incidents.serviceFilter = "*";
  void reload();
});
onBeforeRouteLeave(async () => { await flushHeld(); });
onBeforeUnmount(() => { void flushHeld(); window.clearTimeout(toastTimer); });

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
    :status-held="statusHeld"
    :analysis-wait-long="incidents.analysisWaitLong"
    :trace-detail="incidents.traceDetail"
    :trace-loading="incidents.traceLoading"
    :trace-error="incidents.traceError"
    @inspect="(id) => router.push({ name: 'incidents', params: { id } })"
    @change-status="changeStatus"
    @analyze="incidents.requestAnalysis"
    @refresh-detail="incidentId && incidents.open(incidentId)"
    @inspect-trace="incidents.inspectTrace"
  />
  <p v-if="incidents.error" class="dash-notice dash-notice--error" role="alert">{{ incidents.error === 'not_found' || incidents.error === 'incident_not_found' ? 'Bu olay bulunamadı' : analysisErrorMessage(incidents.error) }}.</p>
  <UndoToast :message="toast" :undoable="toastUndoable" :duration-ms="UNDO_WINDOW_MS" @undo="undo" />
</template>
