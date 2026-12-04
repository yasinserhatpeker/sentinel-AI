<script setup lang="ts">
import { computed } from "vue";

import { rhythmPaths } from "../../telemetry/rhythm-path";
import { isSilent, type RhythmBeat } from "../../telemetry/series";

const props = defineProps<{ beats: RhythmBeat[]; loading: boolean; error: string; deviationServices?: Record<string, string> }>();

const width = 1200;
const height = 150;
const paths = computed(() => rhythmPaths(props.beats, width, height));
const silent = computed(() => !props.beats.length || isSilent(props.beats));
const deviations = computed(() => props.beats.filter((beat) => beat.deviating));
const withData = computed(() => props.beats.filter((beat) => beat.value !== null));
const average = computed(() => withData.value.length ? Math.round(withData.value.reduce((sum, beat) => sum + (beat.value ?? 0), 0) / withData.value.length) : null);
const lastBeat = computed(() => [...props.beats].reverse().find((beat) => beat.value !== null) ?? null);
const minutes = computed(() => props.beats.length);
const summary = computed(() => {
  if (silent.value) return `Son ${minutes.value} dakikada hiçbir servisten istek ölçümü gelmedi.`;
  const missing = props.beats.length - withData.value.length;
  return `Son ${minutes.value} dakikada dakikada ortalama ${average.value} istek. ${deviations.value.length} sapmalı dakika${missing ? `, ${missing} dakika veri yok` : ""}.`;
});
const time = (value: string) => new Date(value).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
</script>

<template>
  <section class="rhythm-band" aria-labelledby="rhythm-title">
    <header class="rhythm-head">
      <div>
        <h2 id="rhythm-title">Sistem ritmi</h2>
        <p>Tüm servislere gelen istekler, dakika dakika. Turuncu atım, dedektörün sapma bulduğu dakikadır.</p>
      </div>
      <dl class="rhythm-figures">
        <div><dt>Son dakika</dt><dd>{{ lastBeat?.value ?? "—" }}<small v-if="lastBeat"> istek</small></dd></div>
        <div><dt>Ortalama</dt><dd>{{ average ?? "—" }}<small v-if="average !== null"> /dk</small></dd></div>
        <div><dt>Sapma</dt><dd :class="{ 'is-warn': deviations.length }">{{ loading && !beats.length ? "—" : deviations.length }}</dd></div>
      </dl>
    </header>

    <div class="rhythm-screen">
      <p v-if="error" class="rhythm-message" role="alert">Ritim verisi alınamadı. Sayfayı yenileyerek tekrar deneyin.</p>
      <p v-else-if="loading && !beats.length" class="rhythm-message" role="status">Ritim ölçülüyor…</p>
      <svg v-else class="rhythm-svg" :viewBox="`0 0 ${width} ${height}`" preserveAspectRatio="none" role="img" :aria-label="summary">
        <defs>
          <linearGradient id="rhythm-sweep" x1="0" x2="1"><stop offset="0" stop-color="var(--color-band)" stop-opacity="0" /><stop offset=".85" stop-color="var(--color-band)" stop-opacity=".0" /><stop offset="1" stop-color="var(--color-band)" stop-opacity=".9" /></linearGradient>
        </defs>
        <g class="rhythm-grid" aria-hidden="true">
          <line v-for="row in 4" :key="`r${row}`" x1="0" :x2="width" :y1="row * 30" :y2="row * 30" />
          <line v-for="col in 11" :key="`c${col}`" :x1="col * 100" :x2="col * 100" y1="0" :y2="height" />
        </g>
        <path v-if="paths.missing" class="rhythm-missing" :d="paths.missing" vector-effect="non-scaling-stroke" />
        <path v-if="paths.normal" class="rhythm-trace" :d="paths.normal" vector-effect="non-scaling-stroke" />
        <path v-for="item in paths.deviating" :key="item.beat.timestamp" class="rhythm-deviation" :d="item.path" vector-effect="non-scaling-stroke" />
        <rect v-if="!silent" class="rhythm-sweeper" x="0" y="0" width="160" :height="height" fill="url(#rhythm-sweep)" />
      </svg>
      <p v-if="!error && !loading && silent" class="rhythm-overlay">Veri gelmiyor</p>
    </div>

    <footer class="rhythm-foot">
      <span>{{ beats[0] ? time(beats[0].timestamp) : "" }}</span>
      <ul v-if="deviations.length" class="rhythm-deviations" aria-label="Sapmalı dakikalar">
        <li v-for="beat in deviations" :key="beat.timestamp">
          <RouterLink :to="{ name: 'anomalies', query: { karar: beat.decisionIds[0] } }">
            <span aria-hidden="true">●</span> {{ time(beat.timestamp) }}<template v-if="deviationServices?.[beat.timestamp]"> · {{ deviationServices[beat.timestamp] }}</template>
          </RouterLink>
        </li>
      </ul>
      <span>şimdi</span>
    </footer>
  </section>
</template>

<style scoped>
.rhythm-band { margin: 18px 0; padding: 22px 24px 16px; border-radius: 18px; background: var(--color-band); color: var(--color-band-ink); box-shadow: 0 18px 40px -24px rgba(8, 18, 31, .6); }
.rhythm-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; }
.rhythm-head h2 { margin: 0; font-size: 18px; letter-spacing: -.02em; }
.rhythm-head p { margin: 5px 0 0; max-width: 56ch; color: var(--color-band-muted); font-size: 13px; line-height: 1.45; }
.rhythm-figures { display: flex; gap: 22px; margin: 0; }
.rhythm-figures div { display: grid; gap: 2px; }
.rhythm-figures dt { color: var(--color-band-muted); font-size: 11px; text-transform: uppercase; letter-spacing: .06em; }
.rhythm-figures dd { margin: 0; font-size: 24px; font-weight: 750; letter-spacing: -.03em; font-variant-numeric: tabular-nums; }
.rhythm-figures small { font-size: 12px; font-weight: 500; color: var(--color-band-muted); }
.rhythm-figures .is-warn { color: var(--color-warn); }
.rhythm-screen { position: relative; margin-top: 16px; height: 150px; border-radius: 12px; overflow: hidden; background: color-mix(in srgb, var(--color-band) 80%, #000); }
.rhythm-svg { display: block; width: 100%; height: 100%; }
.rhythm-grid line { stroke: var(--color-band-line); stroke-width: 1; opacity: .45; vector-effect: non-scaling-stroke; }
.rhythm-trace, .rhythm-deviation, .rhythm-missing { fill: none; stroke-linejoin: round; stroke-linecap: round; }
.rhythm-trace { stroke: var(--color-pulse); stroke-width: 2.2; filter: drop-shadow(0 0 4px color-mix(in srgb, var(--color-pulse) 60%, transparent)); }
.rhythm-deviation { stroke: var(--color-warn); stroke-width: 2.8; filter: drop-shadow(0 0 6px color-mix(in srgb, var(--color-warn) 70%, transparent)); }
.rhythm-missing { stroke: var(--color-silent); stroke-width: 1.6; stroke-dasharray: 5 6; }
.rhythm-sweeper { animation: rhythm-sweep 6s linear infinite; }
@keyframes rhythm-sweep { from { transform: translateX(-160px); } to { transform: translateX(1200px); } }
.rhythm-message, .rhythm-overlay { position: absolute; inset: 0; display: grid; place-items: center; margin: 0; color: var(--color-band-muted); font-size: 14px; }
.rhythm-overlay { pointer-events: none; font-weight: 650; }
.rhythm-foot { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-top: 8px; color: var(--color-band-muted); font-size: 12px; }
.rhythm-deviations { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; margin: 0; padding: 0; list-style: none; }
.rhythm-deviations a { display: inline-flex; align-items: center; gap: 5px; min-height: 28px; padding: 0 10px; border: 1px solid color-mix(in srgb, var(--color-warn) 60%, transparent); border-radius: 999px; color: var(--color-band-ink); font-weight: 650; text-decoration: none; }
.rhythm-deviations a span { color: var(--color-warn); }
.rhythm-deviations a:hover, .rhythm-deviations a:focus-visible { background: color-mix(in srgb, var(--color-warn) 18%, transparent); }
@media (prefers-reduced-motion: reduce) { .rhythm-sweeper { animation: none; display: none; } }
@media (max-width: 640px) { .rhythm-band { padding: 18px 16px 14px; } .rhythm-figures { gap: 14px; } .rhythm-figures dd { font-size: 20px; } .rhythm-screen { height: 120px; } }
</style>
