<script setup lang="ts">
import type { IncidentContext } from "../../analysis/types";

defineProps<{ decisions: IncidentContext["decisions"] }>();
const when = (value: string) => new Date(value).toLocaleString("tr-TR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
const metricName: Record<string, string> = { latency_p95_ms: "p95 gecikme (ms)", error_rate: "hata oranı", cpu_percent: "CPU %", memory_mb: "bellek (MB)", queue_depth: "kuyruk", request_count: "istek", cpu_average: "CPU %", memory_average_mb: "bellek (MB)", db_query_p95_ms: "DB sorgusu p95 (ms)", queue_depth_max: "en uzun kuyruk", failed_task_count: "başarısız görev" };
const ruleName: Record<string, string> = { dependency_within_15m: "Bağımlı servis · 15 dk", same_service_within_15m: "Aynı servis · 15 dk", confirmed_two_windows: "İki pencerede doğrulandı" };
</script>

<template>
  <div class="evidence-table-wrap" tabindex="0" role="region" aria-label="Kanıt tablosu">
    <table class="evidence-table">
      <caption>Bu olayı oluşturan kararlar</caption>
      <thead>
        <tr><th scope="col">Zaman</th><th scope="col">Servis</th><th scope="col">Önem</th><th scope="col">Dedektör</th><th scope="col">Ölçümler</th><th scope="col">Bağlantı</th><th scope="col">Kanıt kimliği</th></tr>
      </thead>
      <tbody>
        <tr v-for="item in decisions" :id="item.evidence_id" :key="item.evidence_id">
          <td data-label="Zaman">{{ when(item.window_start) }}</td>
          <td data-label="Servis"><strong>{{ item.service }}</strong></td>
          <td data-label="Önem"><span class="evidence-severity" :class="`is-${item.severity}`">{{ item.severity === 'critical' ? 'Kritik' : item.severity === 'warning' ? 'Uyarı' : 'Normal' }}</span></td>
          <td data-label="Dedektör"><code>{{ item.detector_type }}</code><small v-if="item.model_version">{{ item.model_version }}</small></td>
          <td data-label="Ölçümler"><span v-for="(value, name) in item.metrics" :key="name" class="evidence-metric">{{ metricName[name] ?? name }}: <b>{{ Number(value).toLocaleString('tr-TR', { maximumFractionDigits: 2 }) }}</b></span></td>
          <td data-label="Bağlantı">{{ ruleName[item.correlation_rule] ?? item.correlation_rule }}</td>
          <td data-label="Kanıt kimliği"><code>{{ item.evidence_id }}</code></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
/* A size container: below the table width each decision becomes a labelled card, so nothing scrolls sideways. */
.evidence-table-wrap { container-type: inline-size; overflow-x: auto; border: 1px solid var(--color-line); border-radius: 12px; }
.evidence-table-wrap:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.evidence-table { width: 100%; min-width: 760px; border-collapse: collapse; font-size: 13px; }
.evidence-table caption { padding: 12px 14px 4px; color: var(--color-muted); font-size: 12px; text-align: left; }
.evidence-table th { padding: 10px 14px; border-bottom: 1px solid var(--color-line); color: var(--color-muted); font-size: 11px; font-weight: 700; text-align: left; text-transform: uppercase; letter-spacing: .05em; }
.evidence-table td { padding: 11px 14px; border-bottom: 1px solid var(--color-line); vertical-align: top; color: var(--color-ink); }
.evidence-table tr:last-child td { border-bottom: 0; }
.evidence-table tr:target td { background: color-mix(in srgb, var(--color-focus) 18%, transparent); }
.evidence-table small { display: block; margin-top: 2px; color: var(--color-muted); }
.evidence-table code { font-size: 11px; color: var(--color-muted); overflow-wrap: anywhere; }
.evidence-metric { display: inline-block; margin: 0 10px 3px 0; white-space: nowrap; }
.evidence-severity { font-weight: 700; }
@container (max-width: 760px) {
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
