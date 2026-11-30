<script setup lang="ts">
import { computed } from "vue";
import type { TelemetryQualityRange, TelemetryQualityResponse } from "../telemetry/types";

const props = defineProps<{
  service: string;
  range: TelemetryQualityRange;
  quality: TelemetryQualityResponse | null;
  loading: boolean;
  error: string;
}>();

const missingMetrics = computed(() => Object.entries(props.quality?.missing_metric_counts ?? {})
  .filter(([, count]) => count > 0)
  .sort(([left], [right]) => left.localeCompare(right)));

function dateLabel(value: string | null) {
  return value ? new Date(value).toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" }) : "Henüz yok";
}

const rawAgeMinutes = computed(() => {
  if (!props.quality?.latest_raw_at) return null;
  const minutes = (Date.parse(props.quality.checked_at) - Date.parse(props.quality.latest_raw_at)) / 60_000;
  return Number.isFinite(minutes) ? Math.max(0, Math.floor(minutes)) : null;
});

const statusLabel = computed(() => ({
  healthy: "Veri akışı güncel",
  complete_feature_lag: "Tam özellik pencereleri geride",
  no_recent_raw_traffic: "Yakın zamanda ham trafik yok",
})[props.quality?.status ?? "healthy"]);
</script>

<template>
  <section class="quality-panel" :aria-label="`${service} veri sağlığı`" :aria-busy="loading">
    <header>
      <div><h2>Veri sağlığı</h2><p>{{ service }} · Yerel · {{ range === 'all' ? 'Tüm zamanlar' : `Son ${range}` }}</p></div>
      <span v-if="quality" class="quality-status" :class="`quality-status--${quality.status}`">{{ statusLabel }}</span>
    </header>
    <p v-if="loading && !quality" class="quality-message" role="status">Veri sağlığı yükleniyor…</p>
    <p v-else-if="error" class="quality-message quality-error" role="alert">Veri sağlığı alınamadı ({{ error }}). Yenileyerek tekrar deneyin.</p>
    <p v-else-if="!quality" class="quality-message">Bu servis için veri sağlığı henüz bulunmuyor.</p>
    <template v-else>
      <p v-if="loading" class="quality-message" role="status">Veri sağlığı güncelleniyor…</p>
      <dl class="quality-grid">
        <div><dt>Son ham ölçüm</dt><dd>{{ dateLabel(quality.latest_raw_at) }}</dd><small v-if="rawAgeMinutes !== null">Kontrol anında {{ rawAgeMinutes }} dakika önce</small></div>
        <div><dt>Son tam özellik dönemi</dt><dd>{{ dateLabel(quality.latest_complete_feature_end) }}</dd></div>
        <div><dt>Beklenen dönem</dt><dd>{{ quality.expected_windows }}</dd></div>
        <div><dt>Oluşturulan dönem</dt><dd>{{ quality.materialized_windows }}</dd></div>
        <div><dt>Kaynağı tam dönem</dt><dd>{{ quality.complete_source_windows }}</dd></div>
        <div><dt>Eksik dönem</dt><dd>{{ quality.missing_windows }}</dd></div>
      </dl>
      <div class="quality-footnote">
        <span>Güncellik eşiği {{ quality.max_age_minutes }} dakika · Kontrol {{ dateLabel(quality.checked_at) }}</span>
        <span v-if="!missingMetrics.length">Eksik metrik yok.</span>
        <span v-else>Eksik metrikler: {{ missingMetrics.map(([metric, count]) => `${metric} (${count})`).join(', ') }}</span>
      </div>
    </template>
  </section>
</template>

<style scoped>
.quality-panel { margin-bottom: 18px; border: 1px solid #d6e2dc; border-radius: 12px; background: #fbfcfb; padding: 20px; box-shadow: 0 6px 16px rgba(12,57,43,.045); }
.quality-panel header { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
.quality-panel h2 { margin: 0; color: #203c33; font-size: 17px; }
.quality-panel header p { margin: 5px 0 0; color: #536b61; font-size: 12px; }
.quality-status { border-radius: 999px; background: #e3f3eb; padding: 6px 10px; color: #176044; font-size: 11px; font-weight: 700; }
.quality-status--complete_feature_lag { background: #fff1d7; color: #70521d; }
.quality-status--no_recent_raw_traffic { background: #fce9e7; color: #85302d; }
.quality-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: 16px 0 0; }
.quality-grid div { border: 1px solid #dce7e2; border-radius: 8px; background: #f7faf8; padding: 11px; }
.quality-grid dt { color: #60766d; font-size: 11px; }
.quality-grid dd { margin: 5px 0 0; color: #214037; font-size: 14px; font-weight: 700; overflow-wrap: anywhere; }
.quality-grid small { display: block; margin-top: 3px; color: #60766d; font-size: 10px; }
.quality-footnote { display: grid; gap: 5px; margin-top: 12px; color: #536b61; font-size: 11px; line-height: 1.5; overflow-wrap: anywhere; }
.quality-message { margin: 14px 0 0; color: #536b61; font-size: 12px; }
.quality-error { color: #85302d; }
@media (max-width: 650px) { .quality-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
