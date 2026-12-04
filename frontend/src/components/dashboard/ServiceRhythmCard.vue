<script setup lang="ts">
import { computed } from "vue";

import { rhythmPaths } from "../../telemetry/rhythm-path";
import { isSilent, type RhythmBeat } from "../../telemetry/series";
import type { OverviewService } from "../../telemetry/types";
import StatusBadge from "./StatusBadge.vue";

const props = defineProps<{ service: OverviewService; beats: RhythmBeat[] }>();
const width = 320;
const height = 56;
const paths = computed(() => rhythmPaths(props.beats, width, height));
const silent = computed(() => !props.beats.length || isSilent(props.beats));
const format = (value: number | null, suffix: string, digits = 0) => (value === null ? "—" : `${value.toFixed(digits)}${suffix}`);
const lastWindow = computed(() => props.service.last_window
  ? new Date(props.service.last_window).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" })
  : null);
</script>

<template>
  <RouterLink class="service-card" :class="{ 'service-card--silent': silent, 'service-card--degraded': service.status === 'degraded' }" :to="{ name: 'service', params: { name: service.service } }">
    <header>
      <strong>{{ service.service }}</strong>
      <StatusBadge :status="service.status" />
    </header>
    <svg class="service-card-rhythm" :viewBox="`0 0 ${width} ${height}`" preserveAspectRatio="none" aria-hidden="true">
      <path v-if="paths.missing" class="mini-missing" :d="paths.missing" vector-effect="non-scaling-stroke" />
      <path v-if="paths.normal" class="mini-trace" :d="paths.normal" vector-effect="non-scaling-stroke" />
      <path v-for="item in paths.deviating" :key="item.beat.timestamp" class="mini-deviation" :d="item.path" vector-effect="non-scaling-stroke" />
    </svg>
    <dl>
      <div><dt>p95 gecikme</dt><dd>{{ format(service.p95_latency_ms, " ms") }}</dd></div>
      <div><dt>Hata oranı</dt><dd>{{ format(service.error_rate_percent, "%", 1) }}</dd></div>
      <div><dt>Son ölçüm</dt><dd>{{ lastWindow ?? "yok" }}</dd></div>
    </dl>
    <p v-if="service.fault" class="service-card-note">Deney çalışıyor: {{ service.fault.fault_type }}</p>
    <p v-else-if="silent" class="service-card-note">Son 60 dakikada istek ölçümü gelmedi.</p>
  </RouterLink>
</template>

<style scoped>
.service-card { display: grid; gap: 12px; padding: 18px; border: 1px solid var(--color-line); border-radius: 14px; background: var(--color-card); color: var(--color-ink); text-decoration: none; box-shadow: 0 6px 14px rgba(16, 33, 53, .05); transition: border-color .2s ease, box-shadow .2s ease, transform .2s ease; }
.service-card:hover, .service-card:focus-visible { border-color: var(--color-primary); box-shadow: 0 12px 24px -12px rgba(16, 33, 53, .35); transform: translateY(-1px); }
.service-card:focus-visible { outline: 3px solid var(--color-focus); outline-offset: 2px; }
.service-card--degraded { border-color: color-mix(in srgb, var(--color-warn) 55%, var(--color-line)); }
.service-card header { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.service-card strong { font-size: 15px; color: var(--color-heading); overflow-wrap: anywhere; }
.service-card-rhythm { width: 100%; height: 56px; border-radius: 8px; background: var(--color-surface-alt); }
.mini-trace, .mini-deviation, .mini-missing { fill: none; stroke-linejoin: round; stroke-linecap: round; }
.mini-trace { stroke: var(--color-primary); stroke-width: 1.6; }
.mini-deviation { stroke: var(--color-warn); stroke-width: 2.2; }
.mini-missing { stroke: var(--color-silent); stroke-width: 1.4; stroke-dasharray: 4 5; }
.service-card dl { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 0; }
.service-card dt { color: var(--color-muted); font-size: 11px; }
.service-card dd { margin: 3px 0 0; font-size: 14px; font-weight: 700; font-variant-numeric: tabular-nums; }
.service-card-note { margin: 0; color: var(--color-muted); font-size: 12px; }
.service-card--silent .service-card-note { color: var(--color-stale); }
</style>
