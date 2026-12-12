<script setup lang="ts">
import { defineCopy, intlLocale } from "../i18n";
import { activeEnvironment } from "../api/workspace-context";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import DeviationMap from "../components/dashboard/DeviationMap.vue";
import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import ServiceLinesChart from "../components/dashboard/ServiceLinesChart.vue";
import ServiceTable from "../components/dashboard/ServiceTable.vue";
import FirstSteps from "../components/dashboard/FirstSteps.vue";
import { bucketFor, bucketMs, rangeMinutes } from "../telemetry/range";
import { deviationCells, isOverviewMetric, mapCells, overviewMetrics, serviceLines, usualValue, type OverviewMetric } from "../telemetry/overview-chart";
import { getSeries } from "../telemetry/service";
import { finishedBuckets } from "../telemetry/chart-state";
import type { TelemetrySeriesResponse } from "../telemetry/types";
import { faultTypeLabel } from "../experiments/labels";
import { getIncidents } from "../incidents/service";
import { leadIncident } from "../incidents/sentinel-voice";
import type { IncidentSummary } from "../incidents/types";
import { useOverviewStore } from "../stores/overview";
import { createLatestGate } from "../stores/request-state";
import { rangeWindow, type TimeRange } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { useWorkspaceStore } from "../stores/workspace";
import { setPageHead, type HeadSentence } from "../stores/page-head";
import { sinceClock } from "../telemetry/clock-suffix";

/* Genel durum as an analysis view (spec dashboard-ui-refresh → option A, requester 2026-12-11): a query bar
   (service, measure, range), four figures, one line per service, a deviation map and the services table.
   Range, service and measure live in the address, so a shared address opens the same view. */
const route = useRoute();
const router = useRouter();
const overview = useOverviewStore();
const session = useSessionStore();
const workspace = useWorkspaceStore();
const awaitingFirstData = computed(() => Boolean(workspace.current && !workspace.current.is_demo && !workspace.hasServices));
const refreshMs = 30_000;

const copy = defineCopy({
  tr: {
    range: "Zaman aralığı", ranges: { "1h": "1 sa", "6h": "6 sa", "24h": "24 sa" } as Record<TimeRange, string>,
    rangeLine: { "1h": "Son 1 saat", "6h": "Son 6 saat", "24h": "Son 24 saat" } as Record<TimeRange, string>,
    measure: "Ölçüm",
    measures: { latency: "Yanıt süresi", errors: "Hatalı istek", traffic: "İstek sayısı" } as Record<OverviewMetric, string>,
    chartTitle: { latency: "Yanıt süresi, servise göre", errors: "Hatalı istek oranı, servise göre", traffic: "İstek sayısı, servise göre" } as Record<OverviewMetric, string>,
    chartHint: { latency: "En yavaş %5’lik isteklerin süresi. Turuncu çizgiler normalin dışındaki servislerdir.", errors: "Hatayla dönen isteklerin payı. Turuncu çizgiler normalin dışındaki servislerdir.", traffic: "Her dilimde gelen istek sayısı. Turuncu çizgiler normalin dışındaki servislerdir." } as Record<OverviewMetric, string>,
    updated: "Güncellendi", updateFailed: "Güncellenemedi, son veri",
    figures: "Temel sayılar",
    open: "Süren olay", noOpen: "Süren olay yok",
    slow: "Sapma gösteren servis", allNormal: "Hepsi normal çalışıyor", recovering: (names: string) => `${names} normale döndü, olay hâlâ açık`, silent: (count: number) => `${count} servisten veri gelmiyor`,
    slowest: "En yavaş servis", usually: (value: string) => `normalde ${value}`,
    failed: "Hatalı istek", noFailed: "Hatayla dönen istek yok", highest: (service: string, value: string) => `en çok ${service} servisinde (${value})`,
    incidentAt: (time: string) => `${time} · olay açıldı`,
    map: "Sapma haritası", mapHint: (minutes: number) => `Her kare ${minutes} dakika. Renk koyulaştıkça sapmalı dakika artar.`,
    cell: (from: string, to: string, minutes: number) => (minutes ? `${from}–${to} · ${minutes} dakika sapma` : `${from}–${to} · sapma yok`),
    services: "Servisler", all: "Tümünü aç",
    now: "şimdi", hoursAgo: (hours: number) => `${hours} sa önce`, minutesAgo: (minutes: number) => `${minutes} dk önce`,
    fault: (fault: string, recovering: boolean) => ` üzerinde ${fault} deneyi ${recovering ? "bitti, servis toparlanıyor" : "sürüyor"}.`,
    seeExperiment: "Deneyi gör", look: "Olaya git",
    // The page sentence (spec dashboard-landing-language AC1).
    allWell: (count: number) => (count === 1 ? "Servisiniz normal çalışıyor." : `${count} servisin hepsi normal çalışıyor.`),
    offSince: (time: string) => ` ${sinceClock(time)} beri normalin dışında.`,
    offNow: (more: number) => (more ? ` ve ${more} servis daha normalin dışında.` : " normalin dışında."),
    backButOpen: " normale döndü, olay hâlâ açık.",
    others: (count: number) => (count ? `Diğer ${count} servis normal çalışıyor.` : ""),
    error: "Servislerin durumu alınamadı. Birazdan yeniden denenecek.",
    seriesError: "Grafik verisi alınamadı. Birazdan yeniden denenecek.",
    emptyTitle: "Henüz izlenen servis yok", emptyAction: "Kurulumu aç",
    empty: "Servisleriniz ölçüm göndermeye başlayınca durumları burada görünür. Kurulum sayfası bağlantıyı adım adım anlatır.",
  },
  en: {
    range: "Time range", ranges: { "1h": "1 h", "6h": "6 h", "24h": "24 h" },
    rangeLine: { "1h": "Last hour", "6h": "Last 6 hours", "24h": "Last 24 hours" },
    measure: "Measure",
    measures: { latency: "Response time", errors: "Failed requests", traffic: "Requests" },
    chartTitle: { latency: "Response time by service", errors: "Failed request rate by service", traffic: "Request count by service" },
    chartHint: { latency: "How long the slowest 5% of requests take. Orange lines are services outside their normal.", errors: "Share of requests that failed. Orange lines are services outside their normal.", traffic: "Requests received in each slice. Orange lines are services outside their normal." },
    updated: "Updated", updateFailed: "Couldn't refresh, last data",
    figures: "Key figures",
    open: "Ongoing incidents", noOpen: "No ongoing incidents",
    slow: "Services with a deviation", allNormal: "All running normally", recovering: (names: string) => `${names} back to normal, incident still open`, silent: (count: number) => `${count} sending no data`,
    slowest: "Slowest service", usually: (value: string) => `usually ${value}`,
    failed: "Failed requests", noFailed: "No failed requests",
    highest: (service: string, value: string) => `most in ${service} (${value})`,
    incidentAt: (time: string) => `${time} · incident opened`,
    map: "Deviation map", mapHint: (minutes: number) => `Each square is ${minutes} minutes. Darker means more minutes with a deviation.`,
    cell: (from: string, to: string, minutes: number) => (minutes ? `${from}–${to} · ${minutes} minutes of deviation` : `${from}–${to} · no deviation`),
    services: "Services", all: "Open all",
    now: "now", hoursAgo: (hours: number) => `${hours} h ago`, minutesAgo: (minutes: number) => `${minutes} min ago`,
    fault: (fault: string, recovering: boolean) => ` has a ${fault} experiment ${recovering ? "that just ended. The service is recovering" : "running"}.`,
    seeExperiment: "View experiment", look: "Go to incident",
    allWell: (count: number) => (count === 1 ? "Your service is working normally." : `All ${count} services are working normally.`),
    offSince: (time: string) => ` has been outside its normal since ${time}.`,
    offNow: (more: number) => (more ? ` and ${more} more service${more === 1 ? "" : "s"} are outside their normal.` : " is outside its normal."),
    backButOpen: " is back to normal. The incident is still open.",
    others: (count: number) => (count === 1 ? "The other service is working normally." : count ? `The other ${count} services are working normally.` : ""),
    error: "Couldn't load the services' status. Trying again shortly.",
    seriesError: "Couldn't load the chart data. Trying again shortly.",
    emptyTitle: "No services are being watched yet", emptyAction: "Open setup",
    empty: "Once your services start sending measurements, their status shows up here. The setup page walks you through connecting them.",
  },
});

const isRange = (value: unknown): value is TimeRange => value === "1h" || value === "6h" || value === "24h";
const range = ref<TimeRange>(isRange(route.query.aralik) ? route.query.aralik : "1h");
const metric = ref<OverviewMetric>(isOverviewMetric(route.query.olcum) ? route.query.olcum : "latency");
watch([range, metric], () => {
  const query = { ...route.query, aralik: range.value, olcum: metric.value };
  void router.replace({ query });
});

const ranges = computed(() => (["1h", "6h", "24h"] as const).map((value) => ({ value, label: copy().ranges[value] })));
const metricOptions = computed(() => (["latency", "errors", "traffic"] as const).map((value) => ({ value, label: copy().measures[value] })));
const allNames = computed(() => [...(overview.data?.services.map((item) => item.service) ?? [])].sort((a, b) => a.localeCompare(b)));
// Orange means outside normal (spec dashboard-landing-language AC2): deviating services are drawn in the
// brand colour, the others in greys. Each grey follows the service's place by name, so it never jumps.
const greys = [86, 64, 48, 36].map((share) => `color-mix(in srgb, var(--color-muted) ${share}%, transparent)`);
const colors = computed(() => Object.fromEntries(allNames.value.map((name, index) => [name, highlight.value.includes(name) ? "var(--color-brand)" : greys[index % greys.length]])));

// Two series: the chosen measure for the chart, and response time for the table's usual value and trend.
const chartData = ref<TelemetrySeriesResponse | null>(null);
const latencyData = ref<TelemetrySeriesResponse | null>(null);
const seriesError = ref(false);
const updatedAt = ref<Date | null>(null);
const updatedText = computed(() => updatedAt.value ? `${seriesError.value ? copy().updateFailed : copy().updated} ${updatedAt.value.toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit", second: "2-digit" })}` : "");
const gate = createLatestGate();
async function loadSeries() {
  const ticket = gate.next();
  const end = new Date();
  const start = new Date(end.getTime() - rangeMinutes[range.value] * 60_000);
  const ask = (name: string) => session.withFreshAccess((token) => getSeries(token, {
    environment: activeEnvironment(), start: start.toISOString(), end: end.toISOString(), bucket: bucketFor[range.value], metric: name,
  }));
  try {
    const latencyMetric = overviewMetrics.latency.metric;
    const wanted = overviewMetrics[metric.value].metric;
    const [latency, chosen] = await Promise.all([ask(latencyMetric), wanted === latencyMetric ? null : ask(wanted)]);
    if (!gate.isCurrent(ticket)) return;
    latencyData.value = latency;
    chartData.value = chosen ?? latency;
    seriesError.value = false;
    updatedAt.value = new Date();
  } catch {
    if (gate.isCurrent(ticket)) seriesError.value = true;
  }
}

const bucket = computed(() => bucketMs[bucketFor[range.value]]);
const chartSpan = computed(() => ({
  start: chartData.value ? Date.parse(chartData.value.start) : Date.now() - rangeMinutes[range.value] * 60_000,
  end: chartData.value ? Date.parse(chartData.value.end) : Date.now(),
}));
// Thicker orange lines mark the services outside their normal now; a silent service is not one of them.
const highlight = computed(() => (overview.data?.services ?? []).filter((item) => item.status === "degraded" || item.status === "recovering").map((item) => item.service));
// Deviating services come first, so the legend names them first.
const chartNames = computed(() => [...allNames.value].sort((a, b) => Number(highlight.value.includes(b)) - Number(highlight.value.includes(a))));
const lines = computed(() => {
  const drawn = serviceLines(chartData.value, overviewMetrics[metric.value].pick, chartNames.value);
  return metric.value === "traffic" ? drawn.map((line) => ({ ...line, points: finishedBuckets(line.points, bucket.value) })) : drawn;
});
const latencyLines = computed(() => serviceLines(latencyData.value, overviewMetrics.latency.pick, allNames.value));
const cellCount = computed(() => mapCells[range.value]);
const cellMinutes = computed(() => rangeMinutes[range.value] / cellCount.value);
const mapRows = computed(() => deviationCells(chartData.value, allNames.value, cellCount.value, bucket.value / 60_000));
const clock = (time: number) => new Date(time).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });
function cellTitle(index: number, minutes: number) {
  const from = chartSpan.value.start + index * cellMinutes.value * 60_000;
  return copy().cell(clock(from), clock(from + cellMinutes.value * 60_000), minutes);
}
const axis = computed(() => {
  const total = rangeMinutes[range.value];
  return [0, 1, 2, 3].map((step) => {
    const ago = total - (total / 4) * step;
    return ago >= 60 ? copy().hoursAgo(Math.round((ago / 60) * 10) / 10) : copy().minutesAgo(Math.round(ago));
  }).concat(copy().now);
});
const ms = (value: number) => `${Math.round(value).toLocaleString(intlLocale())} ms`;
const percent = (value: number) => (value / 100).toLocaleString(intlLocale(), { style: "percent", maximumFractionDigits: 1 });
const whole = (value: number) => Math.round(value).toLocaleString(intlLocale());
// A figure is one number and its unit (ms, %, "/ 5") at the same size; the unit is only muted,
// before or after the number as the language writes it (Turkish "%5", English "5%").
interface Figure { value: string; unit?: string; unitFirst?: boolean }
const msFigure = (value: number): Figure => ({ value: Math.round(value).toLocaleString(intlLocale()), unit: "ms" });
function percentFigure(value: number): Figure {
  const parts = new Intl.NumberFormat(intlLocale(), { style: "percent", maximumFractionDigits: 1 }).formatToParts(value / 100);
  const sign = parts.findIndex((part) => part.type === "percentSign");
  return { value: parts.filter((part) => part.type !== "percentSign" && part.type !== "literal").map((part) => part.value).join(""), unit: "%", unitFirst: sign === 0 };
}
const none: Figure = { value: "—" };
const format = computed(() => (metric.value === "latency" ? ms : metric.value === "errors" ? percent : whole));

// Incidents: the lead open incident marks the chart and fills the first figure.
const incidents = ref<IncidentSummary[]>([]);
async function loadIncidents() {
  try {
    incidents.value = (await session.withFreshAccess((token) => getIncidents(token, { environment: activeEnvironment(), service: "*", ...rangeWindow("24h") }))).results;
  } catch {
    // Optional context; the figures fall back to the overview count.
  }
}
const lead = computed(() => leadIncident(incidents.value));
const marker = computed(() => (lead.value && lead.value.status !== "resolved" ? { time: Date.parse(lead.value.started_at), text: copy().incidentAt(clock(Date.parse(lead.value.started_at))) } : null));

const figures = computed(() => {
  const data = overview.data;
  if (!data) return null;
  const slowNames = data.services.filter((item) => item.status === "degraded").map((item) => item.service);
  // A service whose incident is still open counts here too, so this figure never says "all normal" next to it.
  const recoveringNames = data.services.filter((item) => item.status === "recovering").map((item) => item.service);
  const timed = data.services.filter((item) => item.p95_latency_ms !== null);
  const top = [...timed].sort((a, b) => (b.p95_latency_ms as number) - (a.p95_latency_ms as number))[0];
  const slowest = top ? { service: top.service, p95_latency_ms: top.p95_latency_ms as number } : null;
  const slowestUsual = slowest ? usualValue(latencyLines.value.find((line) => line.service === slowest.service)) : null;
  const counted = data.services.filter((item) => item.error_rate_percent !== null && item.request_count !== null && item.request_count > 0);
  const requests = counted.reduce((sum, item) => sum + (item.request_count as number), 0);
  const failedShare = requests ? counted.reduce((sum, item) => sum + (item.error_rate_percent as number) * (item.request_count as number), 0) / requests : null;
  const worst = [...counted].sort((a, b) => (b.error_rate_percent as number) - (a.error_rate_percent as number))[0];
  const notes = [slowNames.join(", "), recoveringNames.length ? copy().recovering(recoveringNames.join(", ")) : ""].filter(Boolean);
  const slowNote = notes.length ? notes.join(" · ") : copy().allNormal;
  return {
    open: { value: data.open_incidents === null ? "—" : String(data.open_incidents) } as Figure,
    slow: { value: String(slowNames.length + recoveringNames.length), unit: `/ ${data.services.length}` } as Figure,
    slowNote: data.unknown_service_count ? `${slowNote} · ${copy().silent(data.unknown_service_count)}` : slowNote,
    slowest: slowest ? msFigure(slowest.p95_latency_ms) : none,
    slowestNote: slowest ? `${slowest.service}${slowestUsual === null ? "" : ` · ${copy().usually(ms(slowestUsual))}`}` : "",
    failed: failedShare === null ? none : percentFigure(failedShare),
    failedNote: failedShare && worst && (worst.error_rate_percent as number) > 0 ? copy().highest(worst.service, percent(worst.error_rate_percent as number)) : copy().noFailed,
  };
});
// The page opens with one sentence about the state; the deviating name is the only orange text.
const headSentence = computed<HeadSentence | null>(() => {
  const data = overview.data;
  if (!data || !data.services.length) return null;
  const off = data.services.filter((item) => item.status === "degraded").map((item) => item.service);
  const recovering = data.services.filter((item) => item.status === "recovering").map((item) => item.service);
  const open = lead.value && lead.value.status !== "resolved" ? lead.value : null;
  const line = copy().others(data.services.length - off.length - recovering.length);
  if (open && off.includes(open.root_service)) {
    return { parts: [{ text: open.root_service, off: true }, { text: copy().offSince(clock(Date.parse(open.started_at))) }], line };
  }
  if (off.length) return { parts: [{ text: off[0], off: true }, { text: copy().offNow(off.length - 1) }], line };
  if (open) return { parts: [{ text: open.root_service }, { text: copy().backButOpen }], line };
  if (recovering.length) return { parts: [{ text: recovering[0] }, { text: copy().backButOpen }], line };
  return { parts: [{ text: copy().allWell(data.services.length) }] };
});
watch(headSentence, (value) => setPageHead(value), { immediate: true });

const activeFaults = computed(() => [...(overview.data?.active_faults ?? []), ...(overview.data?.recovering_faults ?? [])]);

let timer: number | undefined;
function refresh() {
  void overview.load();
  void loadSeries();
  void loadIncidents();
}
watch([range, metric], () => { void loadSeries(); });
watch(() => overview.data?.open_incidents, (now, before) => { if (before !== undefined && now !== before) void loadIncidents(); });
onMounted(() => {
  refresh();
  timer = window.setInterval(() => { if (document.visibilityState === "visible") refresh(); }, refreshMs);
});
onBeforeUnmount(() => { if (timer !== undefined) window.clearInterval(timer); });
</script>

<template>
  <FirstSteps v-if="awaitingFirstData" />
  <template v-else>
  <Teleport defer to="#dash-head-actions">
    <span v-if="updatedText" class="ov-updated" :class="{ 'is-stale': seriesError }" role="status">{{ updatedText }}</span>
    <SegmentedTabs v-model="range" :options="ranges" :label="copy().range" />
  </Teleport>

  <p v-for="fault in activeFaults" :key="fault.id" class="dash-note ov-fault" role="status">
    <span><strong>{{ fault.service }}</strong>{{ copy().fault(faultTypeLabel(fault.fault_type), fault.status === 'recovering') }}</span>
    <RouterLink class="dash-link" to="/deneyler">{{ copy().seeExperiment }}</RouterLink>
  </p>

  <LoadingSkeleton v-if="overview.status === 'loading'" variant="overview" />
  <p v-else-if="overview.status === 'error'" class="dash-notice dash-notice--error" role="alert">{{ copy().error }}</p>
  <div v-else-if="overview.status === 'empty'" class="dash-empty">
    <p><strong>{{ copy().emptyTitle }}</strong></p>
    <p>{{ copy().empty }}</p>
    <RouterLink class="dash-btn dash-btn--sm" :to="{ name: 'setup' }">{{ copy().emptyAction }}</RouterLink>
  </div>
  <template v-else-if="figures">
    <dl class="ov-figures" :aria-label="copy().figures">
      <div>
        <dt>{{ copy().open }}</dt>
        <dd><small v-if="figures.open.unit && figures.open.unitFirst">{{ figures.open.unit }}</small><span>{{ figures.open.value }}</span><small v-if="figures.open.unit && !figures.open.unitFirst">{{ figures.open.unit }}</small></dd>
        <RouterLink v-if="lead && lead.status !== 'resolved'" class="ov-figure-link dash-link" :to="`/olaylar/${lead.id}`" :title="copy().look">{{ lead.root_service }}</RouterLink>
        <span v-else class="ov-figure-note">{{ copy().noOpen }}</span>
      </div>
      <div>
        <dt>{{ copy().slow }}</dt>
        <dd><small v-if="figures.slow.unit && figures.slow.unitFirst">{{ figures.slow.unit }}</small><span>{{ figures.slow.value }}</span><small v-if="figures.slow.unit && !figures.slow.unitFirst">{{ figures.slow.unit }}</small></dd>
        <span class="ov-figure-note">{{ figures.slowNote }}</span>
      </div>
      <div>
        <dt>{{ copy().slowest }}</dt>
        <dd><small v-if="figures.slowest.unit && figures.slowest.unitFirst">{{ figures.slowest.unit }}</small><span>{{ figures.slowest.value }}</span><small v-if="figures.slowest.unit && !figures.slowest.unitFirst">{{ figures.slowest.unit }}</small></dd>
        <span class="ov-figure-note">{{ figures.slowestNote }}</span>
      </div>
      <div>
        <dt>{{ copy().failed }}</dt>
        <dd><small v-if="figures.failed.unit && figures.failed.unitFirst">{{ figures.failed.unit }}</small><span>{{ figures.failed.value }}</span><small v-if="figures.failed.unit && !figures.failed.unitFirst">{{ figures.failed.unit }}</small></dd>
        <span class="ov-figure-note">{{ figures.failedNote }}</span>
      </div>
    </dl>

    <section class="dash-panel ov-card" aria-labelledby="ov-chart-title">
      <div class="ov-card-head ov-card-head--tabs">
        <div class="ov-card-text">
          <h2 id="ov-chart-title">{{ copy().chartTitle[metric] }}</h2>
          <p>{{ copy().chartHint[metric] }}</p>
        </div>
        <SegmentedTabs v-model="metric" :options="metricOptions" :label="copy().measure" />
      </div>
      <p v-if="seriesError" class="dash-notice dash-notice--error" role="alert">{{ copy().seriesError }}</p>
      <LoadingSkeleton v-else-if="!chartData" variant="chart" :label="copy().chartTitle[metric]" />
      <ServiceLinesChart v-else :lines="lines" :colors="colors" :start="chartSpan.start" :end="chartSpan.end" :bucket-ms="bucket" :format="format" :label="copy().chartTitle[metric]" :marker="marker" :axis="axis" :highlight="highlight" />
    </section>

    <section class="dash-panel ov-card" aria-labelledby="ov-map-title">
      <div class="ov-card-head ov-card-head--row">
        <h2 id="ov-map-title">{{ copy().map }}</h2>
        <p>{{ copy().mapHint(cellMinutes) }}</p>
      </div>
      <DeviationMap :rows="mapRows" :cell-minutes="cellMinutes" :cell-title="cellTitle" />
    </section>

    <section class="ov-services" aria-labelledby="ov-services-title">
      <div class="dash-section-head">
        <h2 id="ov-services-title">{{ copy().services }}</h2>
        <RouterLink class="dash-link" to="/servisler">{{ copy().all }}</RouterLink>
      </div>
      <div class="dash-panel ov-table">
        <ServiceTable v-if="overview.data" :services="overview.data.services" :latency="latencyLines" :start="chartSpan.start" :end="chartSpan.end" :bucket-ms="bucket" :range-label="copy().rangeLine[range]" />
      </div>
    </section>
  </template>
  </template>
</template>

<style scoped>
/* Four columns between hairlines, no box (spec dashboard-landing-language AC3). */
.ov-figures { padding: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0; margin: 0; border-top: 1px solid var(--color-line-strong); }
.ov-figures > div { display: grid; align-content: start; justify-items: start; gap: 4px; min-width: 0; padding: 14px 18px 4px; }
.ov-figures > div:first-child { padding-left: 0; }
.ov-figures > div + div { border-left: 1px solid var(--color-line); }
.ov-fault { margin: -8px 0 0; }
.ov-fault strong { color: var(--color-heading); font-weight: 600; }
.ov-fault .dash-link { margin-left: .5em; }
.ov-figures dt { color: var(--color-muted); font-size: var(--text-sm); }
.ov-figures dd { margin: 0; color: var(--color-heading); font-family: var(--font-mono); font-size: var(--text-xl); font-weight: 500; letter-spacing: -.02em; line-height: 1.2; font-variant-numeric: tabular-nums; white-space: nowrap; }
.ov-figures dd { display: flex; align-items: baseline; }
.ov-figures dd span + small { margin-left: .3em; }
.ov-figures dd small { color: var(--color-muted); font-size: inherit; font-weight: 400; }
.ov-updated { color: var(--color-muted); font-size: var(--text-sm); font-variant-numeric: tabular-nums; white-space: nowrap; }
.ov-updated.is-stale { color: var(--tint-amber-ink); }
.ov-figure-note { max-width: 100%; overflow: hidden; color: var(--color-muted); font-size: var(--text-sm); text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 640px) { .ov-figure-note { white-space: normal; } }
.ov-figure-link { text-decoration: none; }
.ov-card { gap: 14px; }
.ov-card-head { display: grid; gap: 2px; }
.ov-card-head--tabs { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 10px 16px; }
.ov-card-text { display: grid; gap: 2px; flex: 1 1 320px; min-width: 0; }
.ov-card-head--row { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 4px 12px; }
.ov-card-head h2 { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 600; }
.ov-card-head p { margin: 0; color: var(--color-muted); font-size: var(--text-sm); }
.ov-services { display: grid; gap: 12px; }
.ov-table { padding: 0; overflow: hidden; }
@media (max-width: 1100px) {
  .ov-figures { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .ov-figures > div:nth-child(3) { padding-left: 0; border-left: 0; }
  .ov-figures > div:nth-child(n + 3) { border-top: 1px solid var(--color-line); }
}
</style>
