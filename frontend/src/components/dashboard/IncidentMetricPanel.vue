<script setup lang="ts">
import { defineCopy, intlLocale } from "../../i18n";
import { activeEnvironment } from "../../api/workspace-context";
import { computed, ref, watch } from "vue";

import { observedRange } from "../../incidents/incident-story";
import type { IncidentDetail } from "../../incidents/types";
import { createLatestGate, errorCode } from "../../stores/request-state";
import { useSessionStore } from "../../stores/session";
import { getSeries } from "../../telemetry/service";
import type { SeriesBucket, SeriesPoint } from "../../telemetry/types";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";
import MetricChart, { type ChartPoint } from "./MetricChart.vue";

const props = defineProps<{ incident: IncidentDetail }>();
const session = useSessionStore();
const gate = createLatestGate();

// The first metric the root service actually reports is shown.
const copy = defineCopy({
  tr: {
    latency: "Yanıt süresi (ms)", queue: "Kuyrukta bekleyen iş", cpu: "İşlemci (%)", jobs: "iş",
    measurement: "Ölçüm", rangeNote: "Normal aralık olaydan önceki bir saate göre çizilir", loading: "Ölçümler yükleniyor",
    error: (code: string) => `Grafik verisi alınamadı (${code}).`,
    none: "Bu servis için olay çevresinde saklanan ölçüm yok. Kayıtlar saklama süresini aşmış olabilir.",
    noBand: "Olaydan önceki 60 dakikada aralık çizecek kadar ölçüm yok, bu yüzden yalnızca değerler gösteriliyor.",
  },
  en: {
    latency: "Response time (ms)", queue: "Jobs waiting in queue", cpu: "CPU (%)", jobs: "jobs",
    measurement: "Measurement", rangeNote: "The normal range comes from the hour before the incident", loading: "Loading measurements",
    error: (code: string) => `Couldn't load the chart data (${code}).`,
    none: "No stored measurements around this incident for this service. They may be past the retention period.",
    noBand: "Not enough measurements in the 60 minutes before the incident to draw a range, so only the values are shown.",
  },
});

const candidates: Array<{ metric: string; pick: (point: SeriesPoint) => number | null; unit: string; label: string }> = [
  { metric: "http.server.duration", pick: (point) => point.p95, unit: "ms", get label() { return copy().latency; } },
  { metric: "queue.depth", pick: (point) => point.maximum, get unit() { return copy().jobs; }, get label() { return copy().queue; } },
  { metric: "runtime.cpu.usage", pick: (point) => point.average, unit: "%", get label() { return copy().cpu; } },
];

const loading = ref(false);
const error = ref("");
const points = ref<ChartPoint[]>([]);
const chosen = ref<(typeof candidates)[number] | null>(null);
const range = ref({ start: 0, end: 0, bucket: "1m" as SeriesBucket });

const startedAt = computed(() => Date.parse(props.incident.started_at));
const band = computed(() => observedRange(points.value.filter((point) => point.time < startedAt.value).map((point) => point.value)));

function chartWindow() {
  const day = 24 * 60 * 60_000;
  const end = Math.min(Date.now(), Date.parse(props.incident.last_seen_at) + 15 * 60_000);
  const start = Math.max(startedAt.value - 60 * 60_000, end - day);
  const minutes = (end - start) / 60_000;
  const bucket: SeriesBucket = minutes <= 480 ? "1m" : minutes <= 2400 ? "5m" : "15m";
  return { start, end, bucket };
}

async function load() {
  const ticket = gate.next();
  const span = chartWindow();
  range.value = span;
  loading.value = true;
  error.value = "";
  try {
    for (const candidate of candidates) {
      const response = await session.withFreshAccess((token) => getSeries(token, {
        environment: activeEnvironment(), service: props.incident.root_service, metric: candidate.metric,
        start: new Date(span.start).toISOString(), end: new Date(span.end).toISOString(), bucket: span.bucket,
      }));
      const found = (response.series[0]?.points ?? []).flatMap((point) => {
        const value = candidate.pick(point);
        return value === null ? [] : [{ time: Date.parse(point.timestamp), value }];
      });
      if (!gate.isCurrent(ticket)) return;
      if (found.length) { points.value = found; chosen.value = candidate; return; }
    }
    points.value = [];
    chosen.value = null;
  } catch (cause) {
    if (gate.isCurrent(ticket)) { points.value = []; error.value = errorCode(cause); }
  } finally {
    if (gate.isCurrent(ticket)) loading.value = false;
  }
}

watch(() => props.incident.id, () => { void load(); }, { immediate: true });
</script>

<template>
  <section class="incident-metric" aria-labelledby="incident-metric-title">
    <h3 id="incident-metric-title">{{ chosen?.label ?? copy().measurement }} <span>{{ copy().rangeNote }}</span></h3>
    <LoadingSkeleton v-if="loading && !points.length" variant="chart" :label="copy().loading" />
    <p v-else-if="error" class="incident-metric-note" role="alert">{{ copy().error(error) }}</p>
    <p v-else-if="!chosen" class="incident-metric-note">{{ copy().none }}</p>
    <template v-else>
      <MetricChart :points="points" :start="range.start" :end="range.end" :band="band" :marker="startedAt" :unit="chosen.unit" :label="chosen.label" />
      <p v-if="!band" class="incident-metric-note">{{ copy().noBand }}</p>
    </template>
  </section>
</template>

<style scoped>
.incident-metric { padding: 20px 22px; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); }
.incident-metric h3 { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 14px; margin: 0 0 10px; color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.incident-metric h3 span { color: var(--color-muted); font-size: var(--text-xs); font-weight: 500; }
.incident-metric-note { margin: .5rem 0 0; color: var(--color-muted); font-size: var(--text-sm); }
</style>
