<script setup lang="ts">
import { defineCopy, intlLocale } from "../../i18n";
import { computed, ref } from "vue";

import { seriesPath, type ChartPoint } from "../../telemetry/chart-state";

/**
 * Service chart: one line, the normal band and flagged minutes. Pointer or arrow keys
 * show a read-out with the time and whether that value sat inside the normal range.
 * An optional `reference` series (yesterday, already shifted) is drawn dashed under it.
 */
const props = defineProps<{ points: ChartPoint[]; start: number; end: number; band: { low: number; high: number } | null; flagged: number[]; label: string; format: (value: number) => string; mark?: number | null; reference?: ChartPoint[] | null; bucketMs?: number }>();

const width = 800;
const height = 160;
const pad = 8;
const hover = ref<number | null>(null);
const maxValue = computed(() => Math.max(1, ...props.points.map((point) => point.value), ...(props.reference ?? []).map((point) => point.value), props.band?.high ?? 0) * 1.15);
const x = (time: number) => ((time - props.start) / Math.max(1, props.end - props.start)) * width;
const y = (value: number) => height - pad - (value / maxValue.value) * (height - pad * 2);
const line = computed(() => {
  const gap = props.points.length > 1 ? ((props.end - props.start) / props.points.length) * 3 : Infinity;
  return seriesPath(props.points, x, y, gap);
});
const referenceInView = computed(() => (props.reference ?? []).filter((point) => point.time >= props.start && point.time <= props.end));
const referenceLine = computed(() => seriesPath(referenceInView.value, x, y, (props.bucketMs ?? 60_000) * 1.5));
const flaggedSet = computed(() => new Set(props.flagged));
const flaggedPoints = computed(() => props.points.filter((point) => flaggedSet.value.has(point.time)));
const current = computed(() => (hover.value === null ? null : props.points[hover.value] ?? null));
function yesterdayAt(time: number): string | null {
  if (!referenceInView.value.length) return null;
  const half = (props.bucketMs ?? 60_000) / 2;
  const match = referenceInView.value.find((point) => Math.abs(point.time - time) <= half);
  return match ? copy().yesterday(props.format(match.value)) : copy().yesterdayNone;
}
const readout = computed(() => {
  const point = current.value;
  if (!point) return null;
  const high = props.band ? point.value > props.band.high : false;
  return {
    left: `${(x(point.time) / width) * 100}%`,
    flip: x(point.time) / width > 0.72,
    time: new Date(point.time).toLocaleString(intlLocale(), { hour: "2-digit", minute: "2-digit", day: "numeric", month: "short" }),
    value: props.format(point.value),
    state: flaggedSet.value.has(point.time) ? copy().flagged : high ? copy().above : copy().within,
    warn: high || flaggedSet.value.has(point.time),
    yesterday: yesterdayAt(point.time),
  };
});
const summary = computed(() => {
  const last = props.points.at(-1);
  const t = copy();
  const band = props.band ? t.band(props.format(props.band.low), props.format(props.band.high)) : "";
  return `${props.label}. ${last ? t.last(props.format(last.value)) : t.noData} ${band} ${t.marked(props.flagged.length)}`;
});

function nearest(time: number) {
  let best = 0;
  props.points.forEach((point, index) => { if (Math.abs(point.time - time) < Math.abs(props.points[best]!.time - time)) best = index; });
  return best;
}
function move(event: PointerEvent) {
  if (!props.points.length) return;
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
  const ratio = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
  hover.value = nearest(props.start + ratio * (props.end - props.start));
}
function step(by: number) {
  if (!props.points.length) return;
  hover.value = Math.min(props.points.length - 1, Math.max(0, (hover.value ?? props.points.length - 1) + by));
}

const copy = defineCopy({
  tr: {
    yesterday: (value: string) => `Dün: ${value}`, yesterdayNone: "Dün: veri yok",
    flagged: "Sentinel fark etti", above: "Normalin üstünde", within: "Normal aralıkta",
    band: (low: string, high: string) => `Normal aralık ${low}–${high}.`,
    last: (value: string) => `Son değer ${value}.`, noData: "Veri yok.",
    marked: (count: number) => `${count} dakika işaretli.`,
  },
  en: {
    yesterday: (value: string) => `Yesterday: ${value}`, yesterdayNone: "Yesterday: no data",
    flagged: "Noticed by Sentinel", above: "Above normal", within: "Within normal range",
    band: (low: string, high: string) => `Normal range ${low}–${high}.`,
    last: (value: string) => `Latest value ${value}.`, noData: "No data.",
    marked: (count: number) => (count === 1 ? "1 minute flagged." : `${count} minutes flagged.`),
  },
});
</script>

<template>
  <div class="hover-chart" tabindex="0" role="img" :aria-label="summary" @pointermove="move" @pointerleave="hover = null" @keydown.left.prevent="step(-1)" @keydown.right.prevent="step(1)" @blur="hover = null">
    <svg :viewBox="`0 0 ${width} ${height}`" preserveAspectRatio="none" aria-hidden="true">
      <rect v-if="band" class="hc-band" x="0" :width="width" :y="y(band.high)" :height="Math.max(2, y(band.low) - y(band.high))" />
      <line v-if="mark" class="hc-mark" :x1="x(mark)" :x2="x(mark)" y1="0" :y2="height" vector-effect="non-scaling-stroke" />
      <path v-if="referenceLine" class="hc-reference" :d="referenceLine" vector-effect="non-scaling-stroke" />
      <path class="hc-line" :d="line" pathLength="1" vector-effect="non-scaling-stroke" />
      <circle v-for="point in flaggedPoints" :key="point.time" class="hc-flag" :cx="x(point.time)" :cy="y(point.value)" r="4" vector-effect="non-scaling-stroke" />
      <line v-if="current" class="hc-cursor" :x1="x(current.time)" :x2="x(current.time)" y1="0" :y2="height" vector-effect="non-scaling-stroke" />
    </svg>
    <div v-if="readout" class="hc-readout" :class="{ 'is-flip': readout.flip }" :style="{ left: readout.left }">
      <strong>{{ readout.time }}</strong><span>{{ readout.value }}</span><span :class="{ 'is-warn': readout.warn }">{{ readout.state }}</span><span v-if="readout.yesterday">{{ readout.yesterday }}</span>
    </div>
  </div>
</template>

<style scoped>
.hover-chart { position: relative; height: 160px; cursor: crosshair; border-radius: var(--radius-md); }
.hover-chart svg { display: block; width: 100%; height: 100%; }
.hc-band { fill: color-mix(in srgb, var(--color-primary) 10%, transparent); }
.hc-line { fill: none; stroke: var(--color-primary); stroke-width: 2; stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 1; animation: hc-draw 1.6s ease-out forwards; }
.hc-reference { fill: none; stroke: var(--color-muted); stroke-width: 1.5; stroke-dasharray: 5 4; opacity: .85; }
.hc-flag { fill: var(--color-warn); stroke: var(--color-card); stroke-width: 1.5; }
.hc-mark { stroke: var(--color-warn); stroke-width: 1.5; stroke-dasharray: 4 4; }
.hc-cursor { stroke: var(--color-heading); stroke-width: 1; opacity: .5; }
.hc-readout { position: absolute; top: 6px; display: grid; gap: 2px; padding: 8px 10px; border-radius: var(--radius-md); background: var(--color-card); border: 1px solid var(--color-line); box-shadow: var(--shadow-float); color: var(--color-heading); font-size: var(--text-xs); white-space: nowrap; pointer-events: none; transform: translateX(10px); animation: dash-pop 160ms ease; }
.hc-readout.is-flip { transform: translateX(calc(-100% - 10px)); }
.hc-readout span { color: var(--color-muted); }
.hc-readout .is-warn { color: var(--tint-amber-ink); }
@keyframes hc-draw { to { stroke-dashoffset: 0; } }
@media (prefers-reduced-motion: reduce) { .hc-line { stroke-dashoffset: 0; } }
</style>
