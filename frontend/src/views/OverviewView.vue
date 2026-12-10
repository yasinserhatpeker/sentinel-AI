<script setup lang="ts">
import { defineCopy } from "../i18n";
import { activeEnvironment } from "../api/workspace-context";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import RhythmBand from "../components/dashboard/RhythmBand.vue";
import SentinelPanel from "../components/dashboard/SentinelPanel.vue";
import ServiceRhythmCard from "../components/dashboard/ServiceRhythmCard.vue";
import { faultTypeLabel } from "../experiments/labels";
import { getIncident, getIncidents } from "../incidents/service";
import { leadIncident, overviewContext, overviewSuggestion } from "../incidents/sentinel-voice";
import type { IncidentDetail, IncidentSummary } from "../incidents/types";
import { useOverviewStore } from "../stores/overview";
import { rangeWindow } from "../stores/scope";
import { useSeriesStore } from "../stores/series";
import { useSessionStore } from "../stores/session";
import { useWorkspaceStore } from "../stores/workspace";
import FirstSteps from "../components/dashboard/FirstSteps.vue";
import { owlStatus } from "../telemetry/owl-status";
import { rhythmBeats } from "../telemetry/series";
import { rhythmLabels } from "../telemetry/service-view";

const overview = useOverviewStore();
const series = useSeriesStore();
const session = useSessionStore();
const workspace = useWorkspaceStore();
// A customer workspace that has not sent anything yet sees how to connect, not empty charts.
const awaitingFirstData = computed(() => Boolean(workspace.current && !workspace.current.is_demo && !workspace.hasServices));
const refreshMs = 30_000;
let timer: number | undefined;

const incidents = ref<IncidentSummary[]>([]);
const leadDetail = ref<IncidentDetail | null>(null);

const owl = computed(() => owlStatus({ overview: overview.data, loading: overview.loading, error: overview.error }));
const systemBeats = computed(() => (series.data ? rhythmBeats(series.data) : []));
const beatsFor = (service: string) => (series.data ? rhythmBeats(series.data, service) : []);
const deviationServices = computed(() => {
  const byMinute: Record<string, string> = {};
  for (const item of series.data?.deviations ?? []) {
    const key = new Date(item.timestamp).toISOString();
    byMinute[key] = byMinute[key] ? `${byMinute[key]}, ${item.service}` : item.service;
  }
  return byMinute;
});
const labels = computed(() => rhythmLabels(overview.data, systemBeats.value));
const lead = computed(() => leadIncident(incidents.value));
const suggestion = computed(() => overviewSuggestion(lead.value, leadDetail.value));
const context = computed(() => {
  const data = overview.data;
  if (!data) return "";
  return overviewContext({
    degraded: data.degraded_service_count, silent: data.unknown_service_count, total: data.services.length,
    deviations: systemBeats.value.filter((beat) => beat.deviating).length,
  });
});
const activeFaults = computed(() => [...(overview.data?.active_faults ?? []), ...(overview.data?.recovering_faults ?? [])]);

async function loadIncidents() {
  try {
    const list = (await session.withFreshAccess((token) => getIncidents(token, { environment: activeEnvironment(), service: "*", ...rangeWindow("24h") }))).results;
    incidents.value = list;
    const first = leadIncident(list);
    leadDetail.value = first?.analysis_status === "complete"
      ? (await session.withFreshAccess((token) => getIncident(token, first.id, "*"))).incident
      : null;
  } catch {
    // The suggestion is optional; the rest of the overview stays usable.
    leadDetail.value = null;
  }
}

function refresh() {
  void overview.load();
  void series.load({ minutes: 60, bucket: "1m" });
  void loadIncidents();
}

// A finished experiment or a new incident changes the open count; keep the suggestion in step.
watch(() => overview.data?.open_incidents, (now, before) => { if (before !== undefined && now !== before) void loadIncidents(); });

onMounted(() => {
  refresh();
  timer = window.setInterval(() => { if (document.visibilityState === "visible") refresh(); }, refreshMs);
});
onBeforeUnmount(() => { if (timer !== undefined) window.clearInterval(timer); });

const copy = defineCopy({
  tr: {
    steps: "Adımları gör", look: "Olaya bak",
    fault: (fault: string, recovering: boolean) => ` üzerinde ${fault} deneyi ${recovering ? "bitti, servis toparlanıyor" : "sürüyor"}.`,
    seeExperiment: "Deneyi gör", services: "Servisler", all: "Hepsini gör",
    error: "Servislerin durumu alınamadı. Birazdan yeniden denenecek.",
    empty: "Henüz izlenen servis yok. Servisler ölçüm göndermeye başlayınca burada görünecek.",
  },
  en: {
    steps: "See the steps", look: "View incident",
    fault: (fault: string, recovering: boolean) => `: ${fault} experiment ${recovering ? "is over, the service is recovering" : "is running"}.`,
    seeExperiment: "View experiment", services: "Services", all: "See all",
    error: "Couldn't load the services' status. Trying again shortly.",
    empty: "No services are being watched yet. They'll show up here once they start sending measurements.",
  },
});
</script>

<template>
  <FirstSteps v-if="awaitingFirstData" />
  <template v-else>
  <SentinelPanel
    class="dash-rise" style="--rise-delay: 80ms"
    :sentence="owl.sentence"
    :context="context"
    :suggestion="suggestion"
    :alert="owl.tone === 'alert'"
    :action-to="lead ? `/olaylar/${lead.id}` : null"
    :action-label="suggestion ? copy().steps : copy().look"
  />

  <p v-for="fault in activeFaults" :key="fault.id" class="dash-notice dash-rise" role="status">
    <strong>{{ fault.service }}</strong>{{ copy().fault(faultTypeLabel(fault.fault_type), fault.status === 'recovering') }}
    <RouterLink class="dash-link" to="/deneyler">{{ copy().seeExperiment }}</RouterLink>
  </p>

  <RhythmBand class="dash-rise" style="--rise-delay: 160ms" :beats="systemBeats" :loading="series.loading" :error="series.error" :labels="labels" :deviation-services="deviationServices" />

  <section class="dash-rise overview-services" style="--rise-delay: 240ms" aria-labelledby="services-title">
    <div class="dash-section-head">
      <h2 id="services-title">{{ copy().services }}</h2>
      <RouterLink class="dash-link" to="/servisler">{{ copy().all }}</RouterLink>
    </div>
    <LoadingSkeleton v-if="overview.status === 'loading'" variant="overview" />
    <p v-else-if="overview.status === 'error'" class="dash-notice dash-notice--error" role="alert">{{ copy().error }}</p>
    <p v-else-if="overview.status === 'empty'" class="dash-notice">{{ copy().empty }}</p>
    <div v-else-if="overview.data" class="overview-grid">
      <ServiceRhythmCard v-for="(service, index) in overview.data.services" :key="service.service" class="dash-rise" :style="{ '--rise-delay': `${320 + index * 70}ms` }" :service="service" :beats="beatsFor(service.service)" />
    </div>
  </section>
  </template>
</template>

<style scoped>
.overview-services { display: flex; flex-direction: column; gap: 16px; }
.overview-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: 14px; }
</style>
