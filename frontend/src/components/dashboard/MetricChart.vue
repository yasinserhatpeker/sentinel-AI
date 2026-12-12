<script setup lang="ts">
import { defineCopy, intlLocale } from "../../i18n";
import { computed } from "vue";

export interface ChartPoint { time: number; value: number }
/** A moment worth a thin line, for example a release. Drawn muted so orange keeps meaning "outside normal". */
export interface ChartMarker { time: number; label: string }

const props = defineProps<{
  points: ChartPoint[];
  start: number;
  end: number;
  band: { low: number; high: number } | null;
  marker?: number;
  markers?: ChartMarker[];
  unit: string;
  label: string;
}>();

const width = 720;
const height = 220;
const pad = { top: 14, right: 14, bottom: 28, left: 52 };
const plotW = width - pad.left - pad.right;
const plotH = height - pad.top - pad.bottom;

const maxValue = computed(() => Math.max(1, ...props.points.map((point) => point.value), props.band?.high ?? 0) * 1.12);
const x = (time: number) => pad.left + ((time - props.start) / Math.max(1, props.end - props.start)) * plotW;
const y = (value: number) => pad.top + plotH - (value / maxValue.value) * plotH;
const fmt = (value: number) => value.toLocaleString(intlLocale(), { maximumFractionDigits: value < 10 ? 1 : 0 });
const clock = (time: number) => new Date(time).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });

// Consecutive points are joined; a gap longer than two buckets breaks the line.
const line = computed(() => {
  let path = "";
  let previous: ChartPoint | null = null;
  const gap = props.points.length > 1 ? (props.end - props.start) / props.points.length * 3 : Infinity;
  for (const point of props.points) {
    const command = previous && point.time - previous.time <= gap ? "L" : "M";
    path += `${command}${x(point.time).toFixed(1)} ${y(point.value).toFixed(1)}`;
    previous = point;
  }
  return path;
});
const outside = computed(() => props.band ? props.points.filter((point) => point.value > props.band!.high && (props.marker === undefined || point.time >= props.marker)) : []);
const shownMarkers = computed(() => (props.markers ?? []).filter((item) => item.time >= props.start && item.time <= props.end));
const ticks = computed(() => [0, 0.5, 1].map((fraction) => maxValue.value * fraction));
const timeTicks = computed(() => [0, 0.25, 0.5, 0.75, 1].map((fraction) => props.start + (props.end - props.start) * fraction));
const summary = computed(() => {
  const peak = props.points.reduce((best, point) => (point.value > best ? point.value : best), 0);
  const t = copy();
  const band = props.band ? t.band(fmt(props.band.low), fmt(props.band.high), props.unit) : t.noBand;
  const releases = shownMarkers.value.length ? ` ${t.markers(shownMarkers.value.map((item) => `${item.label} ${clock(item.time)}`).join(", "))}` : "";
  return `${props.label}. ${band} ${t.peak(fmt(peak), props.unit)} ${t.outside(outside.value.length)}${releases}`;
});

const copy = defineCopy({
  tr: {
    band: (low: string, high: string, unit: string) => `Olay öncesi gözlenen aralık ${low}–${high} ${unit}.`,
    noBand: "Olay öncesi aralık için yeterli veri yok.",
    peak: (value: string, unit: string) => `En yüksek değer ${value} ${unit}.`,
    outside: (count: number) => `${count} ölçüm aralığın üstünde.`,
    started: "olay başladı",
    legendBand: "Normal aralık (olaydan önceki bir saat)",
    legendOut: "Aralığın üstünde",
    legendMarker: "Sürüm yayını",
    markers: (list: string) => `Grafikte işaretli sürümler ${list}.`,
  },
  en: {
    band: (low: string, high: string, unit: string) => `Range observed before the incident ${low}–${high} ${unit}.`,
    noBand: "Not enough data for a range before the incident.",
    peak: (value: string, unit: string) => `Highest value ${value} ${unit}.`,
    outside: (count: number) => (count === 1 ? "1 reading above the range." : `${count} readings above the range.`),
    started: "incident started",
    legendBand: "Normal range (the hour before the incident)",
    legendOut: "Above the range",
    legendMarker: "Release",
    markers: (list: string) => `Releases marked on the chart ${list}.`,
  },
});
</script>

<template>
  <figure class="metric-chart">
    <svg :viewBox="`0 0 ${width} ${height}`" role="img" :aria-label="summary">
      <g class="chart-axis" aria-hidden="true">
        <g v-for="tick in ticks" :key="tick"><line :x1="pad.left" :x2="width - pad.right" :y1="y(tick)" :y2="y(tick)" /><text :x="pad.left - 8" :y="y(tick) + 4" text-anchor="end">{{ fmt(tick) }}</text></g>
        <text v-for="tick in timeTicks" :key="tick" :x="x(tick)" :y="height - 8" text-anchor="middle">{{ clock(tick) }}</text>
      </g>
      <rect v-if="band" class="chart-band" :x="pad.left" :width="plotW" :y="y(band.high)" :height="Math.max(2, y(band.low) - y(band.high))" />
      <g v-if="marker !== undefined" class="chart-marker"><line :x1="x(marker)" :x2="x(marker)" :y1="pad.top" :y2="pad.top + plotH" /><text :x="x(marker) + 6" :y="pad.top + 12">{{ copy().started }}</text></g>
      <g v-for="item in shownMarkers" :key="`${item.time}-${item.label}`" class="chart-release" aria-hidden="true"><line :x1="x(item.time)" :x2="x(item.time)" :y1="pad.top" :y2="pad.top + plotH" /><text :x="x(item.time) + 6" :y="pad.top + plotH - 6">{{ item.label }}</text></g>
      <path class="chart-line" :d="line" />
      <circle v-for="point in outside" :key="point.time" class="chart-outside" :cx="x(point.time)" :cy="y(point.value)" r="4" />
    </svg>
    <figcaption>
      <span class="legend legend--band">{{ copy().legendBand }}</span>
      <span class="legend legend--line">{{ label }}</span>
      <span class="legend legend--out">{{ copy().legendOut }}</span>
      <span v-if="shownMarkers.length" class="legend legend--release">{{ copy().legendMarker }}</span>
    </figcaption>
  </figure>
</template>

<style scoped>
.metric-chart { margin: 0; }
.metric-chart svg { display: block; width: 100%; height: auto; }
.chart-axis line { stroke: var(--color-line); stroke-width: 1; }
.chart-axis text, .chart-marker text, .chart-release text { fill: var(--color-muted); font-size: var(--text-xs); }
.chart-band { fill: color-mix(in srgb, var(--color-primary) 14%, transparent); stroke: color-mix(in srgb, var(--color-primary) 35%, transparent); stroke-dasharray: 4 4; }
.chart-marker line { stroke: var(--color-warn); stroke-width: 1.5; stroke-dasharray: 5 4; }
.chart-release line { stroke: var(--color-muted); stroke-width: 1; stroke-dasharray: 2 3; }
.chart-line { fill: none; stroke: var(--color-primary); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.chart-outside { fill: var(--color-warn); stroke: var(--color-card); stroke-width: 1.5; }
figcaption { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 6px; color: var(--color-muted); font-size: var(--text-xs); }
.legend::before { content: ""; display: inline-block; width: 14px; height: 10px; margin-right: 6px; border-radius: var(--radius-sm); vertical-align: -1px; }
.legend--band::before { background: color-mix(in srgb, var(--color-primary) 18%, transparent); border: 1px dashed var(--color-primary); }
.legend--line::before { height: 3px; vertical-align: 3px; background: var(--color-primary); }
.legend--release::before { width: 0; height: 12px; border-left: 1px dashed var(--color-muted); border-radius: 0; vertical-align: -2px; }
.legend--out::before { width: 10px; border-radius: 50%; background: var(--color-warn); }
</style>
