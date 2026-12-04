<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from "vue";

import LoadingSkeleton from "../components/LoadingSkeleton.vue";
import OwlStatus from "../components/dashboard/OwlStatus.vue";
import RhythmBand from "../components/dashboard/RhythmBand.vue";
import ServiceRhythmCard from "../components/dashboard/ServiceRhythmCard.vue";
import { faultTypeLabel } from "../analysis/labels";
import { useOverviewStore } from "../stores/overview";
import { useSeriesStore } from "../stores/series";
import { owlStatus } from "../telemetry/owl-status";
import { rhythmBeats } from "../telemetry/series";

const overview = useOverviewStore();
const series = useSeriesStore();
const refreshMs = 30_000;
let timer: number | undefined;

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
const dependencyServices = computed(() => [...new Set(overview.data?.dependencies.flat() ?? [])]);
const activeFaults = computed(() => [...(overview.data?.active_faults ?? []), ...(overview.data?.recovering_faults ?? [])]);
const checkedAt = computed(() => (overview.data ? new Date().toISOString() : null));
// Unknown is not zero: until the overview arrives, counters show a dash.
const count = (value: number | null | undefined) => (value === undefined || value === null ? "—" : String(value));

function refresh() {
  void overview.load();
  void series.load({ minutes: 60, bucket: "1m" });
}

onMounted(() => {
  refresh();
  timer = window.setInterval(() => { if (document.visibilityState === "visible") refresh(); }, refreshMs);
});
onBeforeUnmount(() => { if (timer !== undefined) window.clearInterval(timer); });
</script>

<template>
  <section class="overview" aria-label="Genel durum">
    <OwlStatus :status="owl" :updated-at="checkedAt" />

    <RhythmBand :beats="systemBeats" :loading="series.loading" :error="series.error" :deviation-services="deviationServices" />

    <div class="overview-counters" aria-label="Servis özeti">
      <span><b>{{ count(overview.data?.services.length) }}</b> servis izleniyor</span>
      <span class="is-ok"><b>{{ count(overview.data?.healthy_service_count) }}</b> normal</span>
      <span class="is-bad"><b>{{ count(overview.data?.degraded_service_count) }}</b> sapma var</span>
      <span class="is-stale"><b>{{ count(overview.data?.unknown_service_count) }}</b> veri gelmiyor</span>
      <RouterLink to="/olaylar" class="overview-incidents"><b>{{ count(overview.data?.open_incidents) }}</b> açık olay · İncele →</RouterLink>
      <button class="secondary-button" type="button" :disabled="overview.loading" @click="refresh">Yenile</button>
    </div>

    <div v-for="fault in activeFaults" :key="fault.id" class="overview-fault" role="status">
      <strong>{{ fault.service }}</strong> üzerinde kontrollü deney sürüyor: {{ faultTypeLabel(fault.fault_type) }} ({{ fault.status === 'recovering' ? 'toparlanıyor' : 'aktif' }}).
      <RouterLink to="/deneyler">Deneyi gör</RouterLink>
    </div>

    <LoadingSkeleton v-if="overview.status === 'loading'" variant="overview" />
    <p v-else-if="overview.status === 'error'" class="notice notice--error" role="alert">Sistem özeti alınamadı ({{ overview.error }}). Biraz sonra kendiliğinden yeniden denenecek.</p>
    <p v-else-if="overview.status === 'empty'" class="notice">Henüz izlenen bir servis yok. Yerel demo servisleri çalışınca kartlar burada görünür.</p>
    <template v-else-if="overview.data">
      <h2 class="overview-section-title">Servisler</h2>
      <div class="overview-grid">
        <ServiceRhythmCard v-for="service in overview.data.services" :key="service.service" :service="service" :beats="beatsFor(service.service)" />
      </div>

      <section v-if="dependencyServices.length" class="overview-flow" aria-labelledby="service-flow-title">
        <h2 id="service-flow-title">Servis akışı</h2>
        <p>Siparişten raporlamaya uzanan bağımlılık sırası. Bir servisteki sorun sağındakilere yayılabilir.</p>
        <ol>
          <li v-for="service in dependencyServices" :key="service">{{ service }}</li>
        </ol>
      </section>
    </template>
  </section>
</template>

<style scoped>
.overview { display: grid; gap: 0; }
.overview-counters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 20px; padding: 0 0 18px; border-bottom: 1px solid var(--color-line); color: var(--color-muted); font-size: 13px; }
.overview-counters b { margin-right: 3px; color: var(--color-ink); font-size: 16px; font-variant-numeric: tabular-nums; }
.overview-counters .is-ok b { color: var(--color-ok); }
.overview-counters .is-bad b { color: var(--color-bad); }
.overview-counters .is-stale b { color: var(--color-stale); }
.overview-incidents { color: var(--color-link); font-weight: 650; text-decoration: none; }
.overview-incidents:hover { text-decoration: underline; }
.overview-counters .secondary-button { margin-left: auto; }
.overview-fault { margin-top: 14px; padding: 12px 16px; border: 1px solid color-mix(in srgb, var(--color-warn) 55%, var(--color-line)); border-radius: 12px; background: color-mix(in srgb, var(--color-warn) 8%, var(--color-card)); color: var(--color-ink); font-size: 14px; }
.overview-fault a { margin-left: 6px; color: var(--color-link); font-weight: 650; }
.overview-section-title { margin: 22px 0 12px; color: var(--color-heading); font-size: 17px; }
.overview-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: 14px; }
.overview-flow { margin-top: 22px; padding: 16px 20px; border: 1px solid var(--color-line); border-radius: 14px; background: var(--color-surface-alt); }
.overview-flow h2 { margin: 0; color: var(--color-ink); font-size: 14px; }
.overview-flow p { margin: 4px 0 12px; color: var(--color-muted); font-size: 12px; }
.overview-flow ol { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0; padding: 0; list-style: none; }
.overview-flow li { padding: 6px 11px; border: 1px solid var(--color-line); border-radius: 8px; background: var(--color-card); color: var(--color-ink); font-size: 12px; font-weight: 650; }
.overview-flow li:not(:last-child)::after { content: "→"; margin-left: 14px; margin-right: -4px; color: var(--color-muted); }
</style>
