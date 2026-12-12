<script setup lang="ts">
import { defineCopy, intlLocale } from "../../i18n";
import { activeEnvironment } from "../../api/workspace-context";
import { computed, ref, watch } from "vue";

import { incidentReleases } from "../../incidents/incident-timeline";
import { observedRange } from "../../incidents/incident-story";
import type { IncidentDetail } from "../../incidents/types";
import { createLatestGate, errorCode } from "../../stores/request-state";
import { useSessionStore } from "../../stores/session";
import { getSeries } from "../../telemetry/service";
import type { SeriesBucket, SeriesPoint } from "../../telemetry/types";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";
import MetricChart, { type ChartMarker, type ChartPoint } from "./MetricChart.vue";

const props = defineProps<{ incident: IncidentDetail }>();
const session = useSessionStore();
const gate = createLatestGate();

// The chart opens on the measurement the finding is about. Without one, the first metric the root
// service actually reports is shown (spec incident-signal-consistency).
const copy = defineCopy({
  tr: {
    latency: "Yanıt süresi (ms)", queue: "Kuyrukta bekleyen iş", cpu: "İşlemci (%)", jobs: "iş",
    errors: "Hata oranı (%)", requests: "İstek sayısı", requestUnit: "istek", failed: "Başarısız iş", oldest: "En eski işin bekleme süresi (sn)", seconds: "sn", memory: "Bellek (MB)", query: "Sorgu süresi (ms)",
    measurement: "Ölçüm", rangeNote: "Normal aralık olaydan önceki bir saate göre çizilir", loading: "Ölçümler yükleniyor",
    error: (code: string) => `Grafik verisi alınamadı (${code}).`,
    none: "Bu servis için olay çevresinde saklanan ölçüm yok. Kayıtlar saklama süresini aşmış olabilir.",
    noBand: "Olaydan önceki 60 dakikada aralık çizecek kadar ölçüm yok, bu yüzden yalnızca değerler gösteriliyor.",
  },
  en: {
    latency: "Response time (ms)", queue: "Jobs waiting in queue", cpu: "CPU (%)", jobs: "jobs",
    errors: "Error rate (%)", requests: "Requests", requestUnit: "requests", failed: "Failed jobs", oldest: "Wait of the oldest job (s)", seconds: "s", memory: "Memory (MB)", query: "Query time (ms)",
    measurement: "Measurement", rangeNote: "The normal range comes from the hour before the incident", loading: "Loading measurements",
    error: (code: string) => `Couldn't load the chart data (${code}).`,
    none: "No stored measurements around this incident for this service. They may be past the retention period.",
    noBand: "Not enough measurements in the 60 minutes before the incident to draw a range, so only the values are shown.",
  },
});

type Candidate = { metric: string; pick: (point: SeriesPoint) => number | null; unit: string; label: string };
// Feature field of a finding → the stored series that shows it on the same scale.
const SERIES: Record<string, Candidate> = {
  latency_p95_ms: { metric: "http.server.duration", pick: (point) => point.p95, unit: "ms", get label() { return copy().latency; } },
  error_rate: { metric: "http.server.error_rate", pick: (point) => (point.average === null ? null : point.average * 100), unit: "%", get label() { return copy().errors; } },
  request_count: { metric: "http.server.request_count", pick: (point) => point.count, get unit() { return copy().requestUnit; }, get label() { return copy().requests; } },
  failed_task_count: { metric: "queue.failed_task_count", pick: (point) => point.maximum, get unit() { return copy().jobs; }, get label() { return copy().failed; } },
  queue_depth_max: { metric: "queue.depth", pick: (point) => point.maximum, get unit() { return copy().jobs; }, get label() { return copy().queue; } },
  queue_oldest_age_max_seconds: { metric: "queue.oldest_message_age", pick: (point) => point.maximum, get unit() { return copy().seconds; }, get label() { return copy().oldest; } },
  cpu_average: { metric: "runtime.cpu.usage", pick: (point) => point.average, unit: "%", get label() { return copy().cpu; } },
  memory_average_mb: { metric: "runtime.memory.usage", pick: (point) => point.average, unit: "MB", get label() { return copy().memory; } },
  db_query_p95_ms: { metric: "db.query.duration", pick: (point) => point.p95, unit: "ms", get label() { return copy().query; } },
};
const FALLBACK = ["latency_p95_ms", "queue_depth_max", "cpu_average"];
const candidates = computed(() => {
  const lead = props.incident.finding?.lead_metric;
  return [...new Set([...(lead && SERIES[lead] ? [lead] : []), ...FALLBACK])].map((key) => SERIES[key]!);
});

const loading = ref(false);
const error = ref("");
const points = ref<ChartPoint[]>([]);
const chosen = ref<Candidate | null>(null);
const range = ref({ start: 0, end: 0, bucket: "1m" as SeriesBucket });

const startedAt = computed(() => Date.parse(props.incident.started_at));
// Releases of the incident's services and dependencies, as thin lines (spec incident-page-evidence AC2).
const releaseMarkers = computed<ChartMarker[]>(() => incidentReleases(props.incident).map((item) => ({ time: Date.parse(item.deployed_at), label: `${item.service} ${item.deployment_id}` })));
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
    for (const candidate of candidates.value) {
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
      <MetricChart :points="points" :start="range.start" :end="range.end" :band="band" :marker="startedAt" :markers="releaseMarkers" :unit="chosen.unit" :label="chosen.label" />
      <p v-if="!band" class="incident-metric-note">{{ copy().noBand }}</p>
    </template>
  </section>
</template>

<style scoped>
/* Part of the Deviation step, so no box of its own (spec dashboard-landing-language AC3). */
.incident-metric { padding: 0; }
.incident-metric h3 { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 14px; margin: 0 0 10px; color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.incident-metric h3 span { color: var(--color-muted); font-size: var(--text-xs); font-weight: 500; }
.incident-metric-note { margin: .5rem 0 0; color: var(--color-muted); font-size: var(--text-sm); }
</style>
