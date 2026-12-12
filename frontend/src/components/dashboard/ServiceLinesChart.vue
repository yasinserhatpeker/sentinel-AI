<script setup lang="ts">
import { computed, ref } from "vue";

import { defineCopy, intlLocale } from "../../i18n";
import { seriesPath } from "../../telemetry/chart-state";
import { niceMax, smoothLine, type ServiceLine } from "../../telemetry/overview-chart";

/* One line per service for the chosen measure (spec dashboard-ui-refresh → option A).
   Every service has its own colour so the lines can be told apart. Services that need attention draw
   thicker; hovering or pinning a legend item fades the others. Lines are smoothed (one-bucket spikes
   dropped) and the hover shows raw values. */
const props = defineProps<{
  lines: ServiceLine[];
  colors: Record<string, string>;
  start: number;
  end: number;
  bucketMs: number;
  format: (value: number) => string;
  label: string;
  marker?: { time: number; text: string } | null;
  axis: string[];
  highlight: string[];
}>();

const copy = defineCopy({ tr: { none: "Bu aralıkta ölçüm yok." }, en: { none: "No measurements in this range." } });

const width = 1000;
const height = 240;
const span = computed(() => Math.max(1, props.end - props.start));
const smoothed = computed(() => props.lines.map((line) => ({ ...line, points: smoothLine(line.points) })));
const top = computed(() => niceMax(Math.max(0, ...smoothed.value.flatMap((line) => line.points.map((point) => point.value)))));
const focus = ref<string | null>(null);
const pinned = ref<string | null>(null);
const active = computed(() => focus.value ?? pinned.value);
const lit = (service: string) => (active.value ? active.value === service : props.highlight.includes(service));
const colorOf = (service: string) => props.colors[service] ?? "var(--color-line-strong)";
const dim = (service: string) => Boolean(active.value) && active.value !== service;
const x = (time: number) => ((time - props.start) / span.value) * width;
const y = (value: number) => height - (value / top.value) * (height - 8) - 2;
const hasData = computed(() => props.lines.some((line) => line.points.length));

// Highlighted lines draw last, so they sit on top.
const paths = computed(() => smoothed.value
  .map((line) => ({ service: line.service, d: seriesPath(line.points, x, y, props.bucketMs * 1.5), lit: lit(line.service) }))
  .sort((a, b) => Number(a.lit) - Number(b.lit)));
const markerLeft = computed(() => (props.marker && props.marker.time >= props.start && props.marker.time <= props.end ? (x(props.marker.time) / width) * 100 : null));
const yLabels = computed(() => [top.value, top.value / 2].map((value) => ({ value: props.format(value), top: `${((height - (value / top.value) * (height - 8) - 2) / height) * 100}%` })));

const hover = ref<number | null>(null);
const plot = ref<HTMLElement | null>(null);
function move(event: PointerEvent) {
  const box = plot.value?.getBoundingClientRect();
  if (!box || !hasData.value) return;
  const share = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
  hover.value = Math.round((props.start + share * span.value - props.start) / props.bucketMs) * props.bucketMs + props.start;
}
const readout = computed(() => {
  if (hover.value === null) return null;
  const at = hover.value;
  const rows = [...props.lines].sort((a, b) => Number(lit(b.service)) - Number(lit(a.service))).map((line) => {
    const point = line.points.find((item) => Math.abs(item.time - at) < props.bucketMs / 2);
    return { service: line.service, value: point ? props.format(point.value) : "—", warn: line.deviating.some((time) => Math.abs(time - at) < props.bucketMs / 2) };
  });
  const share = (at - props.start) / span.value;
  return { left: `${share * 100}%`, flip: share > .7, time: new Date(at).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" }), rows };
});
</script>

<template>
  <div class="lines">
    <ul class="lines-legend">
      <li v-for="line in lines" :key="line.service">
        <button type="button" :class="{ 'is-lit': lit(line.service) }" :aria-pressed="pinned === line.service" @mouseenter="focus = line.service" @mouseleave="focus = null" @focus="focus = line.service" @blur="focus = null" @click="pinned = pinned === line.service ? null : line.service">
          <i :style="{ background: colorOf(line.service) }" aria-hidden="true" />{{ line.service }}
        </button>
      </li>
    </ul>
    <div v-if="hasData" ref="plot" class="lines-plot" role="img" :aria-label="label" @pointermove="move" @pointerleave="hover = null">
      <span v-for="item in yLabels" :key="item.top" class="lines-y" :style="{ top: item.top }">{{ item.value }}</span>
      <span v-if="markerLeft !== null && marker" class="lines-tag" :class="{ 'is-flip': markerLeft > 80 }" :style="{ left: `${markerLeft}%` }">{{ marker.text }}</span>
      <svg :viewBox="`0 0 ${width} ${height}`" preserveAspectRatio="none" aria-hidden="true">
        <line v-for="value in [0.25, 0.5, 0.75]" :key="value" class="lines-grid" x1="0" :x2="width" :y1="height * value" :y2="height * value" vector-effect="non-scaling-stroke" />
        <line class="lines-base" x1="0" :x2="width" :y1="height - 1" :y2="height - 1" vector-effect="non-scaling-stroke" />
        <path v-for="item in paths" :key="item.service" class="lines-path" :class="{ 'is-lit': item.lit, 'is-dim': dim(item.service) }" :d="item.d" :style="{ stroke: colorOf(item.service) }" vector-effect="non-scaling-stroke" />
        <line v-if="hover !== null" class="lines-cursor" :x1="x(hover)" :x2="x(hover)" y1="0" :y2="height" vector-effect="non-scaling-stroke" />
      </svg>
      <div v-if="readout" class="lines-readout" :class="{ 'is-flip': readout.flip }" :style="{ left: readout.left }">
        <strong>{{ readout.time }}</strong>
        <span v-for="row in readout.rows" :key="row.service"><i :style="{ background: colorOf(row.service) }" />{{ row.service }}<b :class="{ 'is-warn': row.warn }">{{ row.value }}</b></span>
      </div>
    </div>
    <p v-else class="dash-note lines-empty">{{ copy().none }}</p>
    <div class="lines-axis" aria-hidden="true"><span v-for="item in axis" :key="item">{{ item }}</span></div>
  </div>
</template>

<style scoped>
.lines { display: grid; gap: 10px; }
.lines-legend { display: flex; flex-wrap: wrap; gap: 4px 8px; margin: 0; padding: 0; list-style: none; color: var(--color-ink); font-size: var(--text-sm); }
.lines-legend button { display: inline-flex; align-items: center; gap: 6px; padding: 2px 6px; border: 0; border-radius: var(--radius-sm); background: none; color: var(--color-muted); font: inherit; font-size: var(--text-sm); cursor: pointer; }
.lines-legend button.is-lit { color: var(--color-heading); font-weight: 600; }
@media (hover: hover) { .lines-legend button:hover { background: var(--color-surface); } }
.lines-legend button[aria-pressed="true"] { background: var(--color-surface-alt); color: var(--color-heading); }
.lines-legend i { width: 14px; height: 4px; border-radius: var(--radius-sm); }
.lines-plot { position: relative; height: 240px; touch-action: pan-y; }
.lines-plot svg { display: block; width: 100%; height: 100%; overflow: visible; }
.lines-grid { stroke: var(--color-line); stroke-width: 1; }
.lines-base { stroke: var(--color-line-strong); stroke-width: 1; }
.lines-path { fill: none; stroke-width: 1.5; stroke-linejoin: round; stroke-linecap: round; transition: opacity 120ms ease; }
.lines-path.is-lit { stroke-width: 2.5; }
.lines-path.is-dim { opacity: .18; }
.lines-cursor { stroke: var(--color-muted); stroke-width: 1; stroke-dasharray: 3 3; }
.lines-y { position: absolute; left: 0; z-index: 1; padding-right: 6px; background: var(--color-card); color: var(--color-muted); font-size: var(--text-xs); line-height: 1; transform: translateY(-50%); font-variant-numeric: tabular-nums; }
.lines-tag { position: absolute; top: 4px; z-index: 1; margin-left: 6px; padding: 1px 6px; border-radius: var(--radius-sm); background: var(--tint-amber-bg); color: var(--tint-amber-ink); font-size: var(--text-xs); font-weight: 600; white-space: nowrap; }
.lines-tag.is-flip { margin-left: -6px; transform: translateX(-100%); }
.lines-readout { position: absolute; top: 8px; z-index: 2; display: grid; gap: 3px; min-width: 180px; padding: 8px 10px; border: 1px solid var(--color-line); border-radius: var(--radius-md); background: var(--color-card); box-shadow: var(--shadow-float); font-size: var(--text-xs); pointer-events: none; transform: translateX(12px); }
.lines-readout.is-flip { transform: translateX(calc(-100% - 12px)); }
.lines-readout strong { color: var(--color-heading); }
.lines-readout span { display: grid; grid-template-columns: 8px 1fr auto; align-items: center; gap: 6px; color: var(--color-ink); }
.lines-readout i { width: 8px; height: 3px; border-radius: var(--radius-sm); }
.lines-readout b { color: var(--color-heading); font-variant-numeric: tabular-nums; }
.lines-readout b.is-warn { color: var(--tint-amber-ink); }
.lines-axis { display: flex; justify-content: space-between; color: var(--color-muted); font-size: var(--text-xs); font-variant-numeric: tabular-nums; }
.lines-empty { padding: 40px 0; text-align: center; }
</style>
