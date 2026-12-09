<script setup lang="ts">
import { defineCopy, intlLocale } from "../../i18n";
import type { IncidentContext } from "../../analysis/types";

defineProps<{ decisions: IncidentContext["decisions"] }>();
const when = (value: string) => new Date(value).toLocaleString(intlLocale(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
const copy = defineCopy({
  tr: {
    metrics: { latency_p95_ms: "p95 gecikme (ms)", error_rate: "hata oranı", cpu_percent: "CPU %", memory_mb: "bellek (MB)", queue_depth: "kuyruk", request_count: "istek", cpu_average: "CPU %", memory_average_mb: "bellek (MB)", db_query_p95_ms: "DB sorgusu p95 (ms)", queue_depth_max: "en uzun kuyruk", queue_oldest_age_max_seconds: "en eski iş (sn)", failed_task_count: "başarısız görev" } as Record<string, string>,
    rules: { first_anomaly: "İlk sapma", dependency_within_15m: "Bağımlı servis · 15 dk", same_service_within_15m: "Aynı servis · 15 dk", confirmed_two_windows: "İki pencerede doğrulandı" } as Record<string, string>,
    methods: { isolation_forest: "alışılmış davranışa göre", static_threshold: "sabit sınıra göre", median_mad: "son ölçümlere göre" } as Record<string, string>,
    region: "Kanıt tablosu", caption: "Bu olayı oluşturan kararlar",
    time: "Zaman", service: "Servis", severity: "Önem", detector: "Yakalayan", measurements: "Ölçümler", link: "Bağlantı",
    critical: "Kritik", warning: "Uyarı", normal: "Normal",
  },
  en: {
    metrics: { latency_p95_ms: "p95 latency (ms)", error_rate: "error rate", cpu_percent: "CPU %", memory_mb: "memory (MB)", queue_depth: "queue", request_count: "requests", cpu_average: "CPU %", memory_average_mb: "memory (MB)", db_query_p95_ms: "DB query p95 (ms)", queue_depth_max: "longest queue", queue_oldest_age_max_seconds: "oldest job (s)", failed_task_count: "failed jobs" },
    rules: { first_anomaly: "First deviation", dependency_within_15m: "Dependent service · 15 min", same_service_within_15m: "Same service · 15 min", confirmed_two_windows: "Confirmed over two windows" },
    methods: { isolation_forest: "against usual behaviour", static_threshold: "against a fixed limit", median_mad: "against recent measurements" },
    region: "Evidence table", caption: "Decisions behind this incident",
    time: "Time", service: "Service", severity: "Severity", detector: "Caught by", measurements: "Measurements", link: "Link",
    critical: "Critical", warning: "Warning", normal: "Normal",
  },
});
</script>

<template>
  <div class="evidence-table-wrap" tabindex="0" role="region" :aria-label="copy().region">
    <table class="evidence-table">
      <caption>{{ copy().caption }}</caption>
      <thead>
        <tr><th scope="col">{{ copy().time }}</th><th scope="col">{{ copy().service }}</th><th scope="col">{{ copy().severity }}</th><th scope="col">{{ copy().detector }}</th><th scope="col">{{ copy().measurements }}</th><th scope="col">{{ copy().link }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="item in decisions" :id="item.evidence_id" :key="item.evidence_id">
          <td :data-label="copy().time">{{ when(item.window_start) }}</td>
          <td :data-label="copy().service"><strong>{{ item.service }}</strong></td>
          <td :data-label="copy().severity"><span class="evidence-severity" :class="`is-${item.severity}`">{{ item.severity === 'critical' ? copy().critical : item.severity === 'warning' ? copy().warning : copy().normal }}</span></td>
          <td :data-label="copy().detector">Sentinel<small v-if="copy().methods[item.detector_type]">{{ copy().methods[item.detector_type] }}</small></td>
          <td :data-label="copy().measurements"><template v-for="(value, name) in item.metrics" :key="name"><span v-if="copy().metrics[name]" class="evidence-metric">{{ copy().metrics[name] }}: <b>{{ Number(value).toLocaleString(intlLocale(), { maximumFractionDigits: 2 }) }}</b></span></template></td>
          <td :data-label="copy().link">{{ copy().rules[item.correlation_rule] ?? '' }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
/* A size container: below the table width each decision becomes a labelled card, so nothing scrolls sideways. */
.evidence-table-wrap { container-type: inline-size; overflow-x: auto; border: 1px solid var(--color-line); border-radius: 12px; }
.evidence-table-wrap:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.evidence-table { width: 100%; min-width: 640px; border-collapse: collapse; font-size: 13px; }
.evidence-table caption { padding: 12px 14px 4px; color: var(--color-muted); font-size: 12px; text-align: left; }
.evidence-table th { padding: 10px 14px; border-bottom: 1px solid var(--color-line); color: var(--color-muted); font-size: 11px; font-weight: 700; text-align: left; text-transform: uppercase; letter-spacing: .05em; }
.evidence-table td { padding: 11px 14px; border-bottom: 1px solid var(--color-line); vertical-align: top; color: var(--color-ink); }
.evidence-table tr:last-child td { border-bottom: 0; }
.evidence-table tr:target td { background: color-mix(in srgb, var(--color-focus) 18%, transparent); }
.evidence-table small { display: block; margin-top: 2px; color: var(--color-muted); }
.evidence-metric { display: inline-block; margin: 0 10px 3px 0; white-space: nowrap; }
.evidence-severity { font-weight: 700; }
@container (max-width: 640px) {
  .evidence-table, .evidence-table caption { display: block; min-width: 0; }
  .evidence-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  .evidence-table tbody, .evidence-table tr { display: block; }
  .evidence-table tr { padding: 8px 0; border-bottom: 1px solid var(--color-line); }
  .evidence-table tr:last-child { border-bottom: 0; }
  .evidence-table td { position: relative; display: block; min-height: 26px; padding: 5px 14px 5px 134px; border-bottom: 0; overflow-wrap: anywhere; }
  .evidence-table td::before { content: attr(data-label); position: absolute; top: 7px; left: 14px; width: 110px; color: var(--color-muted); font-size: 11px; font-weight: 700; letter-spacing: .05em; text-transform: uppercase; }
  .evidence-metric { white-space: normal; }
}
.evidence-severity.is-critical { color: var(--color-bad); }
.evidence-severity.is-warning { color: var(--color-stale); }
</style>
