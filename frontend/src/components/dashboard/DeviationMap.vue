<script setup lang="ts">
import { cellLevel } from "../../telemetry/overview-chart";

/* Deviation map (spec dashboard-ui-refresh → option A): one row per service, one square per time slice.
   Darker squares hold more deviating minutes. Each row links to its service. */
defineProps<{ rows: Array<{ service: string; counts: number[] }>; cellMinutes: number; cellTitle: (index: number, minutes: number) => string }>();
</script>

<template>
  <div class="map">
    <div v-for="row in rows" :key="row.service" class="map-row">
      <RouterLink class="map-name" :to="{ name: 'service', params: { name: row.service } }" :title="row.service">{{ row.service }}</RouterLink>
      <div class="map-cells" :style="{ gridTemplateColumns: `repeat(${row.counts.length}, minmax(0, 1fr))` }">
        <i v-for="(minutes, index) in row.counts" :key="index" :class="`is-${cellLevel(minutes, cellMinutes)}`" :title="cellTitle(index, minutes)" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.map { display: grid; gap: 6px; }
.map-row { display: grid; grid-template-columns: minmax(90px, 150px) minmax(0, 1fr); align-items: center; gap: 12px; }
.map-name { overflow: hidden; color: var(--color-heading); font-size: var(--text-sm); font-weight: 500; text-decoration: none; text-overflow: ellipsis; white-space: nowrap; }
@media (hover: hover) { .map-name:hover { color: var(--color-link); text-decoration: underline; } }
.map-cells { display: grid; gap: 2px; }
.map-cells i { height: 18px; border-radius: var(--radius-sm); background: var(--tint-grey-bg); }
.map-cells i.is-1 { background: color-mix(in srgb, var(--tint-amber-mark) 25%, var(--color-card)); }
.map-cells i.is-2 { background: color-mix(in srgb, var(--tint-amber-mark) 50%, var(--color-card)); }
.map-cells i.is-3 { background: var(--tint-amber-mark); }
.map-cells i.is-4 { background: color-mix(in srgb, var(--tint-amber-mark) 70%, #5c2a06); }
</style>
