<script setup lang="ts">
import { computed } from "vue";

import { rhythmPaths } from "../../telemetry/rhythm-path";
import { isSilent, type RhythmBeat } from "../../telemetry/series";
import { serviceGlyph, serviceNote, serviceRole } from "../../telemetry/service-view";
import type { OverviewService } from "../../telemetry/types";
import StatusGlyph from "./StatusGlyph.vue";

const props = defineProps<{ service: OverviewService; beats: RhythmBeat[] }>();
const width = 300;
const height = 44;
const paths = computed(() => rhythmPaths(props.beats, width, height));
const silent = computed(() => !props.beats.length || isSilent(props.beats));
const glyph = computed(() => serviceGlyph(props.service.status));
const role = computed(() => serviceRole(props.service.service));
const note = computed(() => serviceNote(props.service, silent.value));
</script>

<template>
  <RouterLink class="svc-card dash-card" :class="{ 'is-slow': glyph.kind === 'slow', 'is-silent': silent }" :to="{ name: 'service', params: { name: service.service } }">
    <div class="svc-card-head">
      <strong>{{ service.service }}</strong>
      <StatusGlyph :kind="glyph.kind" :label="glyph.label" />
    </div>
    <span v-if="role" class="svc-card-muted">{{ role }}</span>
    <svg class="svc-card-spark" :viewBox="`0 0 ${width} ${height}`" preserveAspectRatio="none" aria-hidden="true">
      <path v-if="silent" class="spark-missing" :d="`M0 ${paths.baseline}H${width}`" vector-effect="non-scaling-stroke" />
      <template v-else>
        <path v-if="paths.missing" class="spark-missing" :d="paths.missing" vector-effect="non-scaling-stroke" />
        <path v-if="paths.normal" class="spark-trace" :class="{ 'is-slow': service.status === 'degraded' }" :d="paths.normal" pathLength="1" vector-effect="non-scaling-stroke" />
        <path v-for="item in paths.deviating" :key="item.beat.timestamp" class="spark-deviation" :d="item.path" vector-effect="non-scaling-stroke" />
      </template>
    </svg>
    <span class="svc-card-muted">{{ note }}</span>
  </RouterLink>
</template>

<style scoped>
.svc-card { display: flex; flex-direction: column; gap: 12px; padding: 18px 18px 16px; border-radius: 14px; color: var(--color-ink); text-decoration: none; }
.svc-card.is-slow { border-color: color-mix(in srgb, var(--color-warn) 45%, var(--color-line)); background: color-mix(in srgb, var(--color-warn) 7%, var(--color-card)); }
.svc-card.is-slow .svc-card-muted:last-child { color: var(--color-warn-ink); font-weight: 600; }
.svc-card.is-silent { border-style: dashed; background: var(--color-surface); }
@media (hover: hover) { .svc-card.is-slow:hover { border-color: var(--color-warn); } }
.svc-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.svc-card-head strong { font-size: 15px; font-weight: 650; overflow-wrap: anywhere; }
.svc-card-muted { color: var(--color-muted); font-size: 13px; }
.svc-card-spark { width: 100%; height: 44px; }
.spark-trace, .spark-deviation, .spark-missing { fill: none; stroke-linejoin: round; stroke-linecap: round; }
.spark-trace { stroke: var(--color-primary); stroke-width: 1.8; stroke-dasharray: 1; }
.spark-trace.is-slow { stroke: var(--color-warn); }
@media (hover: hover) { .svc-card:hover .spark-trace { animation: spark-redraw 900ms ease-out; } }
.spark-deviation { stroke: var(--color-warn); stroke-width: 2.2; }
.spark-missing { stroke: var(--color-silent); stroke-width: 1.6; stroke-dasharray: 5 5; }
@keyframes spark-redraw { from { stroke-dashoffset: 1; } }
</style>
