<script setup lang="ts">
import { computed } from "vue";

import { defineCopy, intlLocale } from "../../i18n";
import { seriesPath } from "../../telemetry/chart-state";
import { usualValue, type ServiceLine } from "../../telemetry/overview-chart";
import { serviceGlyph, serviceRole } from "../../telemetry/service-view";
import type { OverviewService } from "../../telemetry/types";
import StatusGlyph from "./StatusGlyph.vue";

/* Services as one table (spec dashboard-ui-refresh → option A): slow first, then without data, then normal.
   Response time shows now next to its usual value, so a change reads without a chart. */
const props = defineProps<{ services: OverviewService[]; latency: ServiceLine[]; start: number; end: number; bucketMs: number; rangeLabel: string }>();

const copy = defineCopy({
  tr: { service: "Servis", status: "Durum", latency: "Yanıt süresi", now: "Şimdi", usual: "Normalde", errors: "Hatalı istek", rate: "İstek / dk", caption: "Servislerin durumu" },
  en: { service: "Service", status: "Status", latency: "Response time", now: "Now", usual: "Usually", errors: "Failed requests", rate: "Requests / min", caption: "Service status" },
});

const order: Record<OverviewService["status"], number> = { degraded: 0, recovering: 1, unknown: 2, healthy: 3 };
const width = 120;
const height = 26;
const rows = computed(() => [...props.services]
  .sort((a, b) => order[a.status] - order[b.status] || a.service.localeCompare(b.service))
  .map((service) => {
    const line = props.latency.find((item) => item.service === service.service);
    const points = line?.points ?? [];
    const top = Math.max(1, ...points.map((point) => point.value));
    const x = (time: number) => ((time - props.start) / Math.max(1, props.end - props.start)) * width;
    const y = (value: number) => height - 2 - (value / top) * (height - 4);
    return {
      service,
      glyph: serviceGlyph(service.status),
      role: serviceRole(service.service),
      usual: usualValue(line),
      spark: points.length ? seriesPath(points, x, y, props.bucketMs * 1.5) : "",
      slow: Boolean(line?.deviating.length),
    };
  }));
const ms = (value: number | null) => (value === null ? "—" : `${Math.round(value).toLocaleString(intlLocale())} ms`);
const percent = (value: number | null) => (value === null ? "—" : (value / 100).toLocaleString(intlLocale(), { style: "percent", maximumFractionDigits: 1 }));
const whole = (value: number | null) => (value === null ? "—" : Math.round(value).toLocaleString(intlLocale()));
</script>

<template>
  <div class="svc-table-wrap">
    <table class="dash-table svc-table">
      <caption class="sr-only">{{ copy().caption }}</caption>
      <thead>
        <tr>
          <th scope="col" rowspan="2">{{ copy().service }}</th>
          <th scope="col" rowspan="2">{{ copy().status }}</th>
          <th scope="colgroup" colspan="2" class="svc-group">{{ copy().latency }}</th>
          <th scope="col" rowspan="2" class="is-num">{{ copy().errors }}</th>
          <th scope="col" rowspan="2" class="is-num">{{ copy().rate }}</th>
          <th scope="col" rowspan="2" class="svc-trend-col">{{ rangeLabel }}</th>
        </tr>
        <tr>
          <th scope="col" class="is-num">{{ copy().now }}</th>
          <th scope="col" class="is-num">{{ copy().usual }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.service.service">
          <th scope="row">
            <RouterLink class="svc-name" :to="{ name: 'service', params: { name: row.service.service } }">{{ row.service.service }}</RouterLink>
            <small v-if="row.role">{{ row.role }}</small>
          </th>
          <td><StatusGlyph :kind="row.glyph.kind" :label="row.glyph.label" /></td>
          <td class="is-num svc-now" :class="{ 'is-warn': row.glyph.kind === 'slow' }">{{ ms(row.service.p95_latency_ms) }}</td>
          <td class="is-num svc-usual">{{ ms(row.usual) }}</td>
          <td class="is-num">{{ percent(row.service.error_rate_percent) }}</td>
          <td class="is-num">{{ whole(row.service.request_count) }}</td>
          <td class="svc-trend-col">
            <svg v-if="row.spark" class="svc-spark" :viewBox="`0 0 ${width} ${height}`" preserveAspectRatio="none" aria-hidden="true">
              <path :class="row.slow ? 'spark-slow' : 'spark-trace'" :d="row.spark" vector-effect="non-scaling-stroke" />
            </svg>
            <span v-else class="svc-usual">—</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.svc-table-wrap { overflow-x: auto; }
.svc-table { min-width: 760px; }
.svc-table th, .svc-table td { white-space: nowrap; }
.svc-table thead th { vertical-align: bottom; }
.svc-table thead th.svc-group { padding-bottom: 4px; border-bottom: 1px solid var(--color-line); text-align: center; }
.svc-table tbody th { display: grid; gap: 2px; font-weight: 600; }
.svc-table tbody th small { color: var(--color-muted); font-size: var(--text-sm); font-weight: 400; }
.svc-name { color: var(--color-heading); text-decoration: none; }
@media (hover: hover) { .svc-name:hover { color: var(--color-link); text-decoration: underline; } }
.svc-now { color: var(--color-heading); font-weight: 600; }
.svc-now.is-warn { color: var(--tint-amber-ink); }
.svc-usual { color: var(--color-muted); }
.svc-trend-col { width: 140px; }
.svc-spark { display: block; width: 120px; height: 26px; }
.spark-trace, .spark-slow { fill: none; stroke-linejoin: round; stroke-linecap: round; stroke-width: 1.5; }
.spark-trace { stroke: var(--color-heading); }
.spark-slow { stroke: var(--tint-amber-mark); }
</style>
