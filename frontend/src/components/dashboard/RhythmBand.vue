<script setup lang="ts">
import { defineCopy, intlLocale } from "../../i18n";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import { layoutMarkLabels } from "../../telemetry/mark-layout";
import { rhythmPaths } from "../../telemetry/rhythm-path";
import { isSilent, type RhythmBeat } from "../../telemetry/series";
import type { RhythmLabel } from "../../telemetry/service-view";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";
import DriftShapes from "./DriftShapes.vue";

const props = defineProps<{ beats: RhythmBeat[]; loading: boolean; error: string; labels: RhythmLabel[]; deviationServices?: Record<string, string> }>();

const width = 1000;
const height = 150;
const paths = computed(() => rhythmPaths(props.beats, width, height));
const silent = computed(() => !props.beats.length || isSilent(props.beats));
const time = (value: string) => new Date(value).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });
// Marks above the trace for the minutes Sentinel flagged; each links to the service view.
const marks = computed(() => paths.value.deviating.map((item) => {
  const at = new Date(item.beat.timestamp).toISOString();
  const service = props.deviationServices?.[at]?.split(", ")[0] ?? null;
  return { key: item.beat.timestamp, at: item.x / width, left: `${(item.x / width) * 100}%`, label: time(item.beat.timestamp), service, decision: item.beat.decisionIds[0] ?? null };
}));
// Labels are laid out in pixels so nearby minutes share one label and none leaves the card.
const screen = ref<HTMLElement | null>(null);
const screenWidth = ref(0);
let observer: ResizeObserver | null = null;
onMounted(() => {
  if (!screen.value || typeof ResizeObserver === "undefined") return;
  observer = new ResizeObserver(([entry]) => { screenWidth.value = entry?.contentRect.width ?? 0; });
  observer.observe(screen.value);
});
onBeforeUnmount(() => observer?.disconnect());
const markLabels = computed(() => layoutMarkLabels(
  marks.value.map((mark) => ({ at: mark.at, time: mark.label, item: mark })), screenWidth.value, copy().flagged,
).map((label) => ({ ...label, key: label.items[0]!.key, target: label.items.find((mark) => mark.service) ?? null })));
const summary = computed(() => {
  if (silent.value) return copy().silentSummary;
  return marks.value.length ? copy().marked(marks.value.length) : copy().clean;
});

const copy = defineCopy({
  tr: {
    flagged: "Sentinel fark etti",
    silentSummary: "Son bir saatte hiçbir servisten istek ölçümü gelmedi.",
    marked: (count: number) => `Son bir saatin istek ritmi. Sentinel ${count} dakikada sapma gördü.`,
    clean: "Son bir saatin istek ritmi. Sapma yok.",
    title: "Sistem ritmi", live: "Canlı · son bir saat",
    error: "Ritim verisi alınamadı. Birazdan yeniden denenecek.",
    loading: "Ritim ölçülüyor", noData: "Veri gelmiyor",
    hourAgo: "1 saat önce", halfAgo: "30 dk önce", now: "şimdi",
  },
  en: {
    flagged: "Noticed by Sentinel",
    silentSummary: "No service sent request measurements in the last hour.",
    marked: (count: number) => `Request rhythm over the last hour. Sentinel saw deviations in ${count === 1 ? "1 minute" : `${count} minutes`}.`,
    clean: "Request rhythm over the last hour. No deviations.",
    title: "System rhythm", live: "Live · last hour",
    error: "Couldn't load the rhythm data. Trying again shortly.",
    loading: "Measuring the rhythm", noData: "No data",
    hourAgo: "1 hour ago", halfAgo: "30 min ago", now: "now",
  },
});
</script>

<template>
  <section class="rhythm dash-scene" aria-labelledby="rhythm-title">
    <DriftShapes tone="dark" />
    <div class="rhythm-head">
      <h2 id="rhythm-title">{{ copy().title }}</h2>
      <span class="rhythm-live">{{ copy().live }}</span>
    </div>

    <div ref="screen" class="rhythm-screen">
      <p v-if="error" class="rhythm-message" role="alert">{{ copy().error }}</p>
      <LoadingSkeleton v-else-if="loading && !beats.length" class="rhythm-skeleton" variant="chart" tone="dark" :label="copy().loading" />
      <template v-else>
        <span v-if="!silent" class="rhythm-sweep" aria-hidden="true" />
        <svg class="rhythm-svg" :viewBox="`0 0 ${width} ${height}`" preserveAspectRatio="none" role="img" :aria-label="summary">
          <line x1="0" :y1="paths.baseline" :x2="width" :y2="paths.baseline" class="rhythm-base" vector-effect="non-scaling-stroke" />
          <path v-if="paths.missing" class="rhythm-missing" :d="paths.missing" vector-effect="non-scaling-stroke" />
          <path v-if="paths.normal" class="rhythm-trace" :d="paths.normal" pathLength="1" vector-effect="non-scaling-stroke" />
          <path v-for="item in paths.deviating" :key="item.beat.timestamp" class="rhythm-deviation" :d="item.path" vector-effect="non-scaling-stroke" />
        </svg>
        <span v-for="mark in marks" :key="`tick-${mark.key}`" class="rhythm-tick" aria-hidden="true" :style="{ left: mark.left }" />
        <component :is="label.target ? 'RouterLink' : 'span'" v-for="label in markLabels" :key="label.key" class="rhythm-mark" :style="{ left: `${label.left}px` }"
          :to="label.target ? { name: 'service', params: { name: label.target.service }, query: label.target.decision ? { karar: label.target.decision } : {} } : undefined">
          {{ label.text }}
        </component>
        <span v-if="!silent" class="rhythm-now" aria-hidden="true" :style="{ top: `${(paths.baseline / height) * 100}%` }" />
        <p v-if="silent" class="rhythm-message">{{ copy().noData }}</p>
      </template>
    </div>
    <div class="rhythm-axis" aria-hidden="true"><span>{{ copy().hourAgo }}</span><span>{{ copy().halfAgo }}</span><span>{{ copy().now }}</span></div>

    <dl class="rhythm-labels">
      <div v-for="item in labels" :key="item.label"><dt>{{ item.label }}</dt><dd :class="{ 'is-warn': item.warn }">{{ item.value }}</dd></div>
    </dl>
  </section>
</template>

<style scoped>
.rhythm { display: flex; flex-direction: column; gap: 18px; padding: 26px 28px 22px; border-radius: 18px; background: var(--color-scene); color: var(--color-band-ink); }
.rhythm-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 8px; }
.rhythm-head h2 { margin: 0; font-size: 15px; font-weight: 650; letter-spacing: .01em; }
.rhythm-live { color: var(--color-band-muted); font-size: 13px; }
.rhythm-live::before { content: ""; display: inline-block; width: 7px; height: 7px; margin-right: 8px; border-radius: 50%; background: #3fb68b; animation: dash-pulse 1s ease-in-out infinite alternate; }
.rhythm-screen { position: relative; height: 150px; overflow: hidden; }
.rhythm-svg { display: block; width: 100%; height: 100%; }
.rhythm-base { stroke: var(--color-band-line); stroke-width: 1; }
.rhythm-trace, .rhythm-deviation, .rhythm-missing { fill: none; stroke-linejoin: round; stroke-linecap: round; }
.rhythm-trace { stroke: var(--color-pulse); stroke-width: 2; stroke-dasharray: 1; stroke-dashoffset: 1; animation: rhythm-draw 2.4s ease-out forwards; }
.rhythm-deviation { stroke: var(--color-warn); stroke-width: 2.5; animation: rhythm-blip 1.6s ease-in-out infinite alternate; }
.rhythm-missing { stroke: var(--color-silent); stroke-width: 1.6; stroke-dasharray: 5 6; }
.rhythm-sweep { position: absolute; top: 0; bottom: 0; left: -90px; width: 90px; background: linear-gradient(90deg, rgba(127, 178, 229, 0), rgba(127, 178, 229, .16)); animation: rhythm-sweep 5s linear infinite; pointer-events: none; }
.rhythm-mark { position: absolute; top: 2px; color: #f0b27a; font-size: 12px; font-weight: 600; line-height: 16px; white-space: nowrap; text-decoration: none; transform: translateX(-50%); }
.rhythm-tick { position: absolute; top: 21px; width: 1px; height: 16px; background: #f0b27a; }
@media (hover: hover) { a.rhythm-mark:hover { color: #ffd2a8; } }
.rhythm-now { position: absolute; right: 2px; width: 10px; height: 10px; margin-top: -5px; border-radius: 50%; background: var(--color-pulse); }
.rhythm-now::after { content: ""; position: absolute; inset: -4px; border: 2px solid var(--color-pulse); border-radius: 50%; animation: dash-ring 1.6s ease-out infinite; }
.rhythm-message { position: absolute; inset: 0; display: grid; place-items: center; margin: 0; color: var(--color-band-muted); font-size: 14px; font-weight: 600; }
.rhythm-axis { display: flex; justify-content: space-between; color: var(--color-band-muted); font-size: 12px; }
/* Four figures share one row, or two rows of two when the card is narrow. Never three and one. */
.rhythm { container-type: inline-size; }
.rhythm-labels { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 0; padding-top: 6px; border-top: 1px solid var(--color-band-line); }
.rhythm-labels div { display: grid; gap: 4px; padding: 12px 4px; }
.rhythm-labels dt { color: var(--color-band-muted); font-size: 12px; }
.rhythm-labels dd { margin: 0; color: var(--color-band-ink); font-size: 16px; font-weight: 600; }
.rhythm-labels .is-warn { color: #f0b27a; }
@container (max-width: 560px) { .rhythm-labels { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@keyframes rhythm-draw { to { stroke-dashoffset: 0; } }
@keyframes rhythm-blip { to { opacity: .55; } }
@keyframes rhythm-sweep { to { left: 100%; } }
@media (prefers-reduced-motion: reduce) { .rhythm-trace { stroke-dashoffset: 0; } .rhythm-sweep { display: none; } }
@media (max-width: 640px) { .rhythm { padding: 18px 16px 14px; } .rhythm-screen { height: 120px; } }
</style>
