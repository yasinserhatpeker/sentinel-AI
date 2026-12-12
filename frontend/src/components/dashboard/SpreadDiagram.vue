<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import { spreadLayout } from "../../incidents/spread-layout";
import type { IncidentDetail } from "../../incidents/types";

/** Where the incident started and which linked services it reached, from the correlation dependency map. */
const props = defineProps<{ incident: IncidentDetail; dependencies: Array<[string, string]> }>();

const NODE_W = 156;
const NODE_H = 40;
const COL_GAP = 56;
const ROW_GAP = 14;
const PAD = 6;

const layout = computed(() => {
  const firstSeen: Record<string, string> = {};
  for (const item of props.incident.anomalies) {
    if (!firstSeen[item.service] || Date.parse(item.window_start) < Date.parse(firstSeen[item.service])) firstSeen[item.service] = item.window_start;
  }
  return spreadLayout(props.incident.services, props.incident.root_service, props.dependencies, firstSeen);
});
// When the left-to-right flow does not fit, it is drawn top to bottom; either way the
// drawing scales into its box instead of scrolling sideways.
const figure = ref<HTMLElement | null>(null);
const available = ref(Number.POSITIVE_INFINITY);
let observer: ResizeObserver | null = null;
onMounted(() => {
  if (!figure.value || typeof ResizeObserver === "undefined") return;
  observer = new ResizeObserver(([entry]) => { available.value = entry.contentRect.width; });
  observer.observe(figure.value);
});
onBeforeUnmount(() => observer?.disconnect());
const H_GAP = 14;
const V_GAP = 40;
const horizontalWidth = computed(() => PAD * 2 + layout.value.columns * NODE_W + (layout.value.columns - 1) * COL_GAP);
const vertical = computed(() => layout.value.columns > 1 && horizontalWidth.value > available.value);
const width = computed(() => (vertical.value ? PAD * 2 + layout.value.rows * NODE_W + (layout.value.rows - 1) * H_GAP : horizontalWidth.value));
const height = computed(() => (vertical.value
  ? PAD * 2 + layout.value.columns * NODE_H + (layout.value.columns - 1) * V_GAP
  : PAD * 2 + layout.value.rows * NODE_H + (layout.value.rows - 1) * ROW_GAP));
const position = (col: number, row: number) => (vertical.value
  ? { x: PAD + row * (NODE_W + H_GAP), y: PAD + col * (NODE_H + V_GAP) }
  : { x: PAD + col * (NODE_W + COL_GAP), y: PAD + row * (NODE_H + ROW_GAP) });
const nodes = computed(() => layout.value.nodes.map((node) => ({ ...node, ...position(node.col, node.row) })));
const paths = computed(() => layout.value.edges.map((edge) => {
  const from = nodes.value.find((node) => node.service === edge.from)!;
  const to = nodes.value.find((node) => node.service === edge.to)!;
  const key = `${edge.from}>${edge.to}`;
  if (vertical.value) {
    const x1 = from.x + NODE_W / 2;
    const y1 = from.y + NODE_H;
    const x2 = to.x + NODE_W / 2;
    const y2 = to.y - 6;
    const bend = (y2 - y1) / 2;
    return { key, d: `M ${x1} ${y1} C ${x1} ${y1 + bend}, ${x2} ${y2 - bend}, ${x2} ${y2}` };
  }
  const x1 = from.x + NODE_W;
  const y1 = from.y + NODE_H / 2;
  const x2 = to.x - 6;
  const y2 = to.y + NODE_H / 2;
  const bend = (x2 - x1) / 2;
  return { key, d: `M ${x1} ${y1} C ${x1 + bend} ${y1}, ${x2 - bend} ${y2}, ${x2} ${y2}` };
}));
const label = (name: string) => (name.length > 19 ? `${name.slice(0, 18)}…` : name);
</script>

<template>
  <figure ref="figure" class="spread">
    <figcaption class="spread-caption">{{ layout.sentence }}</figcaption>
    <div class="spread-box">
      <svg :viewBox="`0 0 ${width} ${height}`" :style="{ maxWidth: `${width}px` }" role="img" :aria-label="layout.sentence">
        <defs>
          <marker id="spread-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" class="spread-head" />
          </marker>
        </defs>
        <path v-for="path in paths" :key="path.key" :d="path.d" class="spread-edge" marker-end="url(#spread-arrow)" />
        <g v-for="node in nodes" :key="node.service" :transform="`translate(${node.x} ${node.y})`">
          <rect :width="NODE_W" :height="NODE_H" rx="10" :class="node.root ? 'spread-node is-root' : 'spread-node'" />
          <text :x="NODE_W / 2" :y="NODE_H / 2" dominant-baseline="central" text-anchor="middle" :class="node.root ? 'spread-text is-root' : 'spread-text'">{{ label(node.service) }}</text>
        </g>
      </svg>
    </div>
  </figure>
</template>

<style scoped>
.spread { display: grid; gap: 10px; margin: 0; }
.spread-caption { color: var(--color-muted); font-size: var(--text-base); }
.spread { min-width: 0; }
.spread-box { min-width: 0; }
.spread svg { display: block; width: 100%; height: auto; }
.spread-node { fill: var(--color-card); stroke: var(--color-line-strong); stroke-width: 1.5; }
.spread-node.is-root { fill: var(--color-warn); stroke: var(--color-warn-ink); }
.spread-text { fill: var(--color-ink); font-size: var(--text-sm); font-weight: 600; }
.spread-text.is-root { fill: #2b1600; font-weight: 600; }
.spread-edge { fill: none; stroke: var(--color-muted); stroke-width: 1.5; }
.spread-head { fill: var(--color-muted); }
</style>
