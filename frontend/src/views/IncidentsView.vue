<script setup lang="ts">
import { computed, onMounted, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import IncidentWorkspace from "../components/IncidentWorkspace.vue";
import LoadingSkeleton from "../components/LoadingSkeleton.vue";
import SelectField from "../components/SelectField.vue";
import { analysisErrorMessage } from "../analysis/labels";
import { useIncidentsStore } from "../stores/incidents";
import { rangeOptions, useScopeStore, type TimeRange } from "../stores/scope";

const route = useRoute();
const router = useRouter();
const scope = useScopeStore();
const incidents = useIncidentsStore();
const incidentId = computed(() => (typeof route.params.id === "string" ? route.params.id : ""));
const initialLoading = computed(() => incidents.loading && !incidents.loaded);

async function reload() {
  await incidents.loadList();
  if (incidentId.value) await incidents.open(incidentId.value);
}

watch(incidentId, (id) => {
  if (id) void incidents.open(id);
  else incidents.clearSelection();
});
onMounted(() => { void reload(); });

function selectIncidentService(value: string) {
  incidents.serviceFilter = value;
  void reload();
}
function selectAnalysisRange(value: string) {
  scope.analysisRange = value as TimeRange;
  void reload();
}

// While an AI analysis is pending, poll every 3 s for up to 30 attempts.
watch([() => incidents.selected?.id, () => incidents.selected?.analysis?.status], ([id, status], _previous, onCleanup) => {
  incidents.analysisWaitLong = false;
  if (!id || status !== "pending") return;
  let cancelled = false;
  let attempts = 0;
  let timer: number | undefined;
  const poll = async () => {
    await incidents.poll(id);
    if (cancelled || incidents.selected?.id !== id || incidents.selected.analysis?.status !== "pending") return;
    attempts += 1;
    if (attempts >= 30) { incidents.analysisWaitLong = true; return; }
    timer = window.setTimeout(poll, 3000);
  };
  timer = window.setTimeout(poll, 3000);
  onCleanup(() => { cancelled = true; if (timer !== undefined) window.clearTimeout(timer); });
});
</script>

<template>
  <section class="scope-bar" aria-label="Analiz kapsamı">
    <label>Servis<SelectField :model-value="incidents.serviceFilter" :options="[{ label: 'Tüm servisler', value: '*' }, ...scope.serviceOptions]" @update:model-value="selectIncidentService" /></label>
    <label>Zaman aralığı<SelectField :model-value="scope.analysisRange" :options="rangeOptions" @update:model-value="selectAnalysisRange" /></label>
    <button class="secondary-button" :disabled="incidents.loading" @click="reload">Yenile</button>
  </section>

  <IncidentWorkspace
    v-if="!initialLoading"
    :incidents="incidents.list"
    :selected="incidents.selected"
    :busy="incidents.loading"
    :analysis-wait-long="incidents.analysisWaitLong"
    :trace-detail="incidents.traceDetail"
    :trace-loading="incidents.traceLoading"
    :trace-error="incidents.traceError"
    @inspect="(id) => router.push({ name: 'incidents', params: { id } })"
    @change-status="incidents.changeStatus"
    @analyze="incidents.requestAnalysis"
    @refresh-detail="incidentId && incidents.open(incidentId)"
    @inspect-trace="incidents.inspectTrace"
  />
  <p v-if="incidents.error" class="notice notice--error" role="alert">{{ incidents.error === 'not_found' || incidents.error === 'incident_not_found' ? 'Bu olay bulunamadı ya da seçili kapsamda değil' : analysisErrorMessage(incidents.error) }}.</p>
  <div v-if="incidents.loading && !initialLoading" class="refresh-indicator" role="status">Veriler güncelleniyor</div>
  <LoadingSkeleton v-if="initialLoading" variant="analysis" />
</template>
