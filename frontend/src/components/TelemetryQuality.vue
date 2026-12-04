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
      <div><h2>Veri sağlığı</h2><p>{{ service }} · {{ range === 'all' ? 'Tüm zamanlar' : `Son ${range}` }}</p><p v-if="quality">{{ statusLabel }}</p></div>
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
.quality-panel { margin-bottom: 18px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); padding: 20px; box-shadow: 0 6px 16px rgba(16, 33, 53, .045); }
.quality-panel header { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
.quality-panel h2 { margin: 0; color: var(--color-ink); font-size: 17px; }
.quality-panel header p { margin: 5px 0 0; color: var(--color-muted); font-size: 12px; }
.quality-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: 16px 0 0; }
.quality-grid div { border: 1px solid var(--color-line); border-radius: 8px; background: var(--color-surface-alt); padding: 11px; }
.quality-grid dt { color: var(--color-muted); font-size: 11px; }
.quality-grid dd { margin: 5px 0 0; color: var(--color-ink); font-size: 14px; font-weight: 700; overflow-wrap: anywhere; }
.quality-grid small { display: block; margin-top: 3px; color: var(--color-muted); font-size: 10px; }
.quality-footnote { display: grid; gap: 5px; margin-top: 12px; color: var(--color-muted); font-size: 11px; line-height: 1.5; overflow-wrap: anywhere; }
.quality-message { margin: 14px 0 0; color: var(--color-muted); font-size: 12px; }
.quality-error { color: #85302d; }
@media (max-width: 650px) { .quality-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
