<script setup lang="ts">
import { defineCopy, formatPercent, intlLocale } from "../i18n";
import { activeEnvironment } from "../workspace-context";
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import HoverChart from "../components/dashboard/HoverChart.vue";
import OwlMark from "../components/shared/OwlMark.vue";
import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import StatusGlyph from "../components/dashboard/StatusGlyph.vue";
import { getAnomaly, getIncidents } from "../analysis/service";
import { incidentShortTitle, statusLabel } from "../analysis/sentinel-finding";
import { serviceSentence } from "../analysis/sentinel-voice";
import type { IncidentSummary } from "../analysis/types";
import { useOverviewStore } from "../stores/overview";
import { createLatestGate, errorCode as toErrorCode } from "../stores/request-state";
import { rangeWindow, useScopeStore, type TimeRange } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { chartState, DAY_MS, normalBand, shiftPoints, type ChartPoint } from "../telemetry/chart-state";
import { getSeries } from "../telemetry/service";
import { serviceGlyph, serviceRole } from "../telemetry/service-view";
import type { SeriesBucket, SeriesPoint } from "../telemetry/types";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const overview = useOverviewStore();
const gate = createLatestGate();

const copy = defineCopy({
  tr: {
    ranges: { "1h": "Son 1 saat", "6h": "6 saat", "24h": "24 saat" } as Record<TimeRange, string>,
    rangeWords: { "1h": "Son bir saatte", "6h": "Son 6 saatte", "24h": "Son 24 saatte" } as Record<TimeRange, string>,
    startWords: { "1h": "1 saat önce", "6h": "6 saat önce", "24h": "dün bu saat" } as Record<TimeRange, string>,
    latency: "Yanıt süresi", errors: "Hatalar", traffic: "Trafik",
    requests: (value: string) => `${value} istek`,
    latencyWarn: "En yavaş istekler her zamankinden geç dönüyor.", latencyOk: "En yavaş istekler bile olağan sürede dönüyor.",
    errorsWarn: "Hatayla dönen istekler her zamankinden fazla.", errorsOk: "Hatayla dönen istekler olağan seviyede.",
    trafficWarn: "Gelen istek sayısı olağanın dışında.", trafficOk: "Gelen istek sayısı olağan.",
    services: "Servisler", rangeLabel: "Zaman aralığı", yesterday: "Dün bu saatte",
    notFound: (name: string) => `“${name}” adında izlenen bir servis yok. Yukarıdan bir servis seçin.`,
    error: (code: string) => `Servis ölçümleri alınamadı (${code}).`,
    ready: "İnceleme hazır, olaya bak", openIncident: "Açık olaya bak",
    loading: (title: string) => `${title} yükleniyor`, empty: "Bu aralıkta ölçüm yok.", normal: "Normal aralık", now: "şimdi",
    noYesterday: "Dün bu saatlerde ölçüm yok, karşılaştırma çizgisi çizilmedi.",
    dependencies: "Bağımlılıklar",
    deps: (callers: string[], callees: string[]) => `${callers.length ? `${callers.join(", ")} bu servisi çağırıyor` : "Bu servisi çağıran izlenen bir servis yok"}${callees.length ? `. Bu servis de ${callees.join(", ")} servisine bağlı.` : "."} Bir servisteki sorun sağındakilere yayılabilir.`,
    recent: "Son olaylar", noRecent: "Son 24 saatte bu serviste olay yok.",
  },
  en: {
    ranges: { "1h": "Last hour", "6h": "6 hours", "24h": "24 hours" },
    rangeWords: { "1h": "Over the last hour", "6h": "Over the last 6 hours", "24h": "Over the last 24 hours" },
    startWords: { "1h": "1 hour ago", "6h": "6 hours ago", "24h": "this time yesterday" },
    latency: "Response time", errors: "Errors", traffic: "Traffic",
    requests: (value: string) => `${value} requests`,
    latencyWarn: "Even the slowest requests are coming back later than usual.", latencyOk: "Even the slowest requests come back in the usual time.",
    errorsWarn: "More requests are failing than usual.", errorsOk: "Failed requests are at their usual level.",
    trafficWarn: "Incoming requests are outside the usual range.", trafficOk: "Incoming requests are at their usual level.",
    services: "Services", rangeLabel: "Time range", yesterday: "Same time yesterday",
    notFound: (name: string) => `No watched service is called “${name}”. Pick a service above.`,
    error: (code: string) => `Couldn't load the service measurements (${code}).`,
    ready: "Review ready, view incident", openIncident: "View open incident",
    loading: (title: string) => `Loading ${title.toLowerCase()}`, empty: "No measurements in this range.", normal: "Normal range", now: "now",
    noYesterday: "No measurements at this time yesterday, so there's no comparison line.",
    dependencies: "Dependencies",
    deps: (callers: string[], callees: string[]) => `${callers.length ? `${callers.join(", ")} ${callers.length === 1 ? "calls" : "call"} this service` : "No watched service calls this service"}${callees.length ? `. This service depends on ${callees.join(", ")}.` : "."} A problem in one service can spread to the ones on its right.`,
    recent: "Recent incidents", noRecent: "No incidents in this service in the last 24 hours.",
  },
});

const ranges: Array<{ value: TimeRange; readonly label: string }> = (["1h", "6h", "24h"] as const).map((value) => ({ value, get label() { return copy().ranges[value]; } }));
const bucketFor: Record<TimeRange, SeriesBucket> = { "1h": "1m", "6h": "5m", "24h": "15m" };
const bucketMs: Record<SeriesBucket, number> = { "1m": 60_000, "5m": 300_000, "15m": 900_000 };
const startWords = computed(() => copy().startWords);

interface ChartDef { key: string; readonly title: string; metric: string; pick: (point: SeriesPoint) => number | null; format: (value: number) => string; note: (state: { warn: boolean }) => string }
const whole = (value: number) => Math.round(value).toLocaleString(intlLocale());
const charts: ChartDef[] = [
  { key: "latency", get title() { return copy().latency; }, metric: "http.server.duration", pick: (point) => point.p95, format: (value) => `${whole(value)} ms`, note: ({ warn }) => (warn ? copy().latencyWarn : copy().latencyOk) },
  { key: "errors", get title() { return copy().errors; }, metric: "http.server.error_rate", pick: (point) => (point.average === null ? null : point.average * 100), format: (value) => formatPercent(value), note: ({ warn }) => (warn ? copy().errorsWarn : copy().errorsOk) },
  { key: "traffic", get title() { return copy().traffic; }, metric: "http.server.request_count", pick: (point) => point.count, format: (value) => copy().requests(whole(value)), note: ({ warn }) => (warn ? copy().trafficWarn : copy().trafficOk) },
];

const serviceName = computed(() => (typeof route.params.name === "string" ? route.params.name : ""));
const range = ref<TimeRange>(scope.serviceRange);
const chartWindow = ref({ start: 0, end: 0 });
const loading = ref(false);
const error = ref("");
const data = ref<Record<string, ChartPoint[]>>({});
const flagged = ref<number[]>([]);
const decisionMark = ref<number | null>(null);
const incidents = ref<IncidentSummary[]>([]);
const compare = ref(false);
const reference = ref<Record<string, ChartPoint[]>>({});
const referenceGate = createLatestGate();
const referenceLoading = ref(false);

const overviewService = computed(() => overview.data?.services.find((item) => item.service === serviceName.value) ?? null);
const glyph = computed(() => serviceGlyph(overviewService.value?.status ?? "unknown"));
const services = computed(() => overview.data?.services.map((item) => ({ name: item.service, glyph: serviceGlyph(item.status) })) ?? scope.services.map((name) => ({ name, glyph: null })));
const sentence = computed(() => serviceSentence({
  status: overviewService.value?.status ?? null,
  flagged: flagged.value.length,
  rangeLabel: copy().rangeWords[range.value],
  aboveUsual: panels.value.filter((panel) => panel.state.warn).map((panel) => panel.title.toLocaleLowerCase(intlLocale())),
}));
// A name that is not a watched service shows only the not-found note, no empty charts or verdict.
const unknownService = computed(() => error.value === "telemetry_service_not_found" || (Boolean(overview.data) && scope.loaded && !overview.data!.services.some((item) => item.service === serviceName.value) && !scope.services.includes(serviceName.value)));
const openIncident = computed(() => incidents.value.find((item) => item.status !== "resolved") ?? null);
const callers = computed(() => (overview.data?.dependencies ?? []).filter(([, to]) => to === serviceName.value).map(([from]) => from));
const callees = computed(() => (overview.data?.dependencies ?? []).filter(([from]) => from === serviceName.value).map(([, to]) => to));
const panels = computed(() => charts.map((chart) => {
  const points = data.value[chart.key] ?? [];
  const band = normalBand(points, flagged.value);
  const state = chartState(points, band);
  return { ...chart, points, band, state, reference: compare.value ? reference.value[chart.key] ?? [] : null };
}));
const clock = (value: string) => new Date(value).toLocaleString(intlLocale(), { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

async function load() {
  const service = serviceName.value;
  if (!service) return;
  const ticket = gate.next();
  const span = rangeWindow(range.value);
  chartWindow.value = { start: Date.parse(span.start), end: Date.parse(span.end) };
  loading.value = true;
  error.value = "";
  try {
    const responses = await Promise.all(charts.map((chart) => session.withFreshAccess((token) => getSeries(token, { environment: activeEnvironment(), service, metric: chart.metric, bucket: bucketFor[range.value], ...span }))));
    const listed = await session.withFreshAccess((token) => getIncidents(token, { environment: activeEnvironment(), service, ...rangeWindow("24h") })).catch(() => null);
    if (!gate.isCurrent(ticket)) return;
    const next: Record<string, ChartPoint[]> = {};
    charts.forEach((chart, index) => { next[chart.key] = toPoints(chart, responses[index]!.series[0]?.points ?? []); });
    data.value = next;
    flagged.value = [...new Set(responses.flatMap((response) => response.deviations.filter((item) => item.service === service).map((item) => Date.parse(item.timestamp))))];
    incidents.value = listed?.results.slice(0, 4) ?? [];
  } catch (cause) {
    if (!gate.isCurrent(ticket)) return;
    data.value = {};
    error.value = toErrorCode(cause);
  } finally {
    if (gate.isCurrent(ticket)) loading.value = false;
  }
}

function toPoints(chart: ChartDef, points: SeriesPoint[]): ChartPoint[] {
  return points.flatMap((point) => {
    const value = chart.pick(point);
    return value === null ? [] : [{ time: Date.parse(point.timestamp), value }];
  });
}

/** Same window 24 hours earlier, shifted onto today's time axis. Loaded only while the toggle is on. */
async function loadReference() {
  const service = serviceName.value;
  if (!compare.value || !service) return;
  const ticket = referenceGate.next();
  referenceLoading.value = true;
  const span = rangeWindow(range.value);
  const shifted = { start: new Date(Date.parse(span.start) - DAY_MS).toISOString(), end: new Date(Date.parse(span.end) - DAY_MS).toISOString() };
  const responses = await Promise.all(charts.map((chart) => session.withFreshAccess((token) => getSeries(token, { environment: activeEnvironment(), service, metric: chart.metric, bucket: bucketFor[range.value], ...shifted })).catch(() => null)));
  if (!referenceGate.isCurrent(ticket)) return;
  const next: Record<string, ChartPoint[]> = {};
  charts.forEach((chart, index) => { next[chart.key] = shiftPoints(toPoints(chart, responses[index]?.series[0]?.points ?? []), DAY_MS); });
  reference.value = next;
  referenceLoading.value = false;
}

/** An old anomaly link carries only a decision id: find its service, then mark its minute. */
async function resolveDecision() {
  const id = typeof route.query.karar === "string" ? route.query.karar : "";
  decisionMark.value = null;
  if (!id) return;
  try {
    const anomaly = (await session.withFreshAccess((token) => getAnomaly(token, id))).anomaly;
    if (!serviceName.value || serviceName.value !== anomaly.service) {
      await router.replace({ name: "service", params: { name: anomaly.service }, query: { karar: id } });
      return;
    }
    decisionMark.value = Date.parse(anomaly.window_start);
  } catch {
    decisionMark.value = null;
  }
}

watch(serviceName, async (name) => {
  if (!name) {
    if (typeof route.query.karar === "string") { await resolveDecision(); return; }
    await scope.loadServices();
    if (scope.selectedService) void router.replace({ name: "service", params: { name: scope.selectedService } });
    return;
  }
  scope.selectedService = name;
  data.value = {};
  reference.value = {};
  void load();
  void loadReference();
  void resolveDecision();
}, { immediate: true });
watch(range, (value) => { scope.serviceRange = value; void load(); void loadReference(); });
watch(compare, (on) => { if (on) void loadReference(); });
onMounted(() => { if (!overview.data) void overview.load(); });
</script>

<template>
  <nav class="svc-switch dash-rise" :aria-label="copy().services">
    <RouterLink v-for="item in services" :key="item.name" :to="{ name: 'service', params: { name: item.name } }" :aria-current="item.name === serviceName ? 'page' : undefined">
      <StatusGlyph v-if="item.glyph" :kind="item.glyph.kind" :label="item.name" /><template v-else>{{ item.name }}</template>
    </RouterLink>
  </nav>

  <section v-if="serviceName && unknownService" class="svc-panel svc-missing dash-rise" role="alert">
    <h2>{{ serviceName }}</h2>
    <p class="dash-note">{{ copy().notFound(serviceName) }}</p>
  </section>

  <template v-else-if="serviceName">
    <header class="svc-head dash-rise" style="--rise-delay: 60ms">
      <div class="svc-title">
        <h2>{{ serviceName }}</h2>
        <StatusGlyph :kind="glyph.kind" :label="glyph.label" />
      </div>
      <p v-if="serviceRole(serviceName)" class="dash-note">{{ serviceRole(serviceName) }}.</p>
      <div class="svc-controls">
        <SegmentedTabs v-model="range" :options="ranges" :label="copy().rangeLabel" />
        <button type="button" class="svc-compare" :aria-pressed="compare" @click="compare = !compare"><span class="svc-compare-swatch" aria-hidden="true" />{{ copy().yesterday }}</button>
      </div>
    </header>

    <p v-if="error" class="dash-notice dash-notice--error" role="alert">{{ copy().error(error) }}</p>

    <section class="svc-sentinel dash-scene dash-rise" style="--rise-delay: 120ms" aria-label="Sentinel">
      <OwlMark :size="44" :alert="glyph.kind === 'slow'" />
      <p><strong>Sentinel:</strong> {{ sentence }}
        <RouterLink v-if="openIncident" class="dash-link" :to="`/olaylar/${openIncident.id}`">{{ openIncident.analysis_status === 'complete' ? copy().ready : copy().openIncident }}</RouterLink>
      </p>
    </section>

    <section v-for="(panel, index) in panels" :key="panel.key" class="svc-panel dash-rise" :style="{ '--rise-delay': `${180 + index * 60}ms` }" :aria-labelledby="`panel-${panel.key}`">
      <div class="svc-panel-head">
        <h2 :id="`panel-${panel.key}`">{{ panel.title }}</h2>
        <i v-if="loading && !panel.points.length" class="skeleton-line skeleton-line--inline" aria-hidden="true" />
        <span v-else :class="{ 'is-warn': panel.state.warn }">{{ panel.state.label }}</span>
      </div>
      <HoverChart v-if="panel.points.length" :points="panel.points" :start="chartWindow.start" :end="chartWindow.end" :band="panel.band" :flagged="flagged" :label="panel.title" :format="panel.format" :mark="decisionMark" :reference="panel.reference" :bucket-ms="bucketMs[bucketFor[range]]" />
      <LoadingSkeleton v-else-if="loading" variant="chart" :label="copy().loading(panel.title)" />
      <p v-else class="dash-note svc-empty">{{ copy().empty }}</p>
      <div class="svc-axis" aria-hidden="true"><span>{{ startWords[range] }}</span><span v-if="panel.band">{{ copy().normal }}</span><span>{{ copy().now }}</span></div>
      <p v-if="panel.points.length" class="dash-note">{{ panel.note(panel.state) }}</p>
      <p v-if="panel.reference && !panel.reference.length && !referenceLoading" class="dash-note">{{ copy().noYesterday }}</p>
    </section>

    <section v-if="callers.length || callees.length" class="svc-panel dash-rise" style="--rise-delay: 360ms" aria-labelledby="deps-title">
      <h2 id="deps-title">{{ copy().dependencies }}</h2>
      <div class="svc-chain">
        <template v-for="name in callers" :key="`in-${name}`"><RouterLink class="svc-chip" :to="{ name: 'service', params: { name } }">{{ name }}</RouterLink><span aria-hidden="true">→</span></template>
        <span class="svc-chip is-self">{{ serviceName }}</span>
        <template v-for="name in callees" :key="`out-${name}`"><span aria-hidden="true">→</span><RouterLink class="svc-chip" :to="{ name: 'service', params: { name } }">{{ name }}</RouterLink></template>
      </div>
      <p class="dash-note">{{ copy().deps(callers, callees) }}</p>
    </section>

    <section class="svc-panel dash-rise" style="--rise-delay: 420ms" aria-labelledby="recent-title">
      <h2 id="recent-title">{{ copy().recent }}</h2>
      <p v-if="!incidents.length" class="dash-note">{{ copy().noRecent }}</p>
      <RouterLink v-for="incident in incidents" :key="incident.id" class="svc-incident" :to="`/olaylar/${incident.id}`">
        <span><strong>{{ incidentShortTitle(incident) }}</strong><small>{{ clock(incident.started_at) }}</small></span>
        <span :class="`is-${incident.status}`">{{ statusLabel(incident.status) }}</span>
      </RouterLink>
    </section>
  </template>
</template>

<style scoped>
.svc-switch { display: flex; flex-wrap: wrap; gap: 4px 18px; border-bottom: 1px solid var(--color-line); }
.svc-switch a { padding: 10px 2px; border-bottom: 2px solid transparent; color: var(--color-muted); text-decoration: none; transition: color 170ms ease, border-color 170ms ease; }
@media (hover: hover) { .svc-switch a:hover { color: var(--color-ink); border-bottom-color: var(--color-control-line); } }
.svc-switch a[aria-current="page"] { border-bottom-color: var(--color-heading); color: var(--color-ink); }
.svc-switch :deep(.status-glyph) { color: inherit; font-size: 14px; }
.svc-head { display: grid; gap: 10px; justify-items: start; }
.svc-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.svc-compare { display: inline-flex; align-items: center; gap: 8px; min-height: 36px; padding: 0 12px; border: 1px solid var(--color-control-line); border-radius: 10px; background: var(--color-control); color: var(--color-ink); font-size: 14px; font-weight: 600; cursor: pointer; }
@media (hover: hover) { .svc-compare:hover { background: var(--color-control-hover); } }
.svc-compare[aria-pressed="true"] { border-color: var(--color-heading); box-shadow: inset 0 0 0 1px var(--color-heading); }
.svc-compare-swatch { width: 18px; border-top: 2px dashed var(--color-muted); }
.svc-title { display: flex; flex-wrap: wrap; align-items: center; gap: 14px; }
.svc-title h2 { margin: 0; color: var(--color-heading); font-size: 22px; font-weight: 700; letter-spacing: -.02em; }
.svc-sentinel { display: flex; align-items: center; gap: 16px; padding: 16px 20px; border-radius: 14px; background: var(--color-sentinel-surface); color: var(--color-heading); }
.svc-sentinel p { margin: 0; font-family: var(--font-serif); font-size: 18px; line-height: 1.45; }
.svc-sentinel strong { font-family: var(--font-sans); font-size: 15px; }
.svc-sentinel .dash-link { font-family: var(--font-sans); font-size: 15px; }
.svc-panel { display: grid; gap: 12px; padding: 20px 22px; border: 1px solid var(--color-line); border-radius: 14px; background: var(--color-card); }
.svc-panel h2 { margin: 0; color: var(--color-heading); font-size: 16px; font-weight: 650; }
.svc-panel-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 8px; }
.svc-panel-head span { color: var(--color-muted); font-size: 13px; font-weight: 600; }
.svc-panel-head .is-warn { color: var(--color-warn-ink); }
.svc-axis { display: flex; justify-content: space-between; color: var(--color-muted); font-size: 12px; }
.svc-empty { padding: 20px 0; }
.svc-chain { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; color: var(--color-muted); }
.svc-chip { padding: 7px 12px; border: 1px solid var(--color-line); border-radius: 9px; background: var(--color-card); color: var(--color-ink); font-size: 13px; font-weight: 600; text-decoration: none; transition: border-color 170ms ease, transform 190ms ease; }
@media (hover: hover) { a.svc-chip:hover { border-color: var(--color-line-strong); transform: translateY(-1px); } }
.svc-chip.is-self { border-color: var(--color-heading); background: var(--color-heading); color: var(--color-on-heading); }
.svc-incident { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 6px; border-bottom: 1px solid var(--color-line); color: var(--color-ink); text-decoration: none; transition: padding 190ms ease, background-color 170ms ease; }
@media (hover: hover) { .svc-incident:hover { padding-left: 12px; background: var(--color-surface-alt); } }
.svc-incident span:first-child { display: grid; gap: 3px; }
.svc-incident small { color: var(--color-muted); }
.is-open { color: var(--color-warn-ink); font-weight: 700; }
.is-investigating { color: var(--color-primary); font-weight: 700; }
.is-resolved { color: var(--color-muted); font-weight: 600; }
</style>
