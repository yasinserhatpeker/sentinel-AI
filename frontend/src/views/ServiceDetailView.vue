<script setup lang="ts">
import { defineCopy, formatPercent, intlLocale } from "../i18n";
import { activeEnvironment } from "../api/workspace-context";
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import HoverChart from "../components/dashboard/HoverChart.vue";
import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import StatusGlyph from "../components/dashboard/StatusGlyph.vue";
import StatusPill from "../components/dashboard/StatusPill.vue";
import SelectMenu from "../components/shared/SelectMenu.vue";
import { incidentStatusTone } from "../incidents/status-tone";
import { getAnomaly, getIncidents } from "../incidents/service";
import { incidentShortTitle, statusLabel } from "../incidents/sentinel-finding";
import { serviceSentence } from "../incidents/sentinel-voice";
import type { IncidentSummary } from "../incidents/types";
import { useOverviewStore } from "../stores/overview";
import { createLatestGate, errorCode as toErrorCode } from "../stores/request-state";
import { rangeWindow, useScopeStore, type TimeRange } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { chartState, DAY_MS, finishedBuckets, normalBand, shiftPoints, type ChartPoint } from "../telemetry/chart-state";
import { getSeries } from "../telemetry/service";
import { serviceGlyph, serviceRole } from "../telemetry/service-view";
import type { SeriesPoint } from "../telemetry/types";
import { bucketFor, bucketMs } from "../telemetry/range";
import { setPageHead } from "../stores/page-head";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const overview = useOverviewStore();
const gate = createLatestGate();

const copy = defineCopy({
  tr: {
    // The page sentence: the service name, then its state (spec dashboard-landing-language AC1).
    head: { degraded: " normalin dışında.", healthy: " normal çalışıyor.", recovering: " normale döndü, olay hâlâ açık.", unknown: " şu an ölçüm göndermiyor." },
    ranges: { "1h": "1 sa", "6h": "6 sa", "24h": "24 sa" } as Record<TimeRange, string>,
    rangeWords: { "1h": "Son bir saatte", "6h": "Son 6 saatte", "24h": "Son 24 saatte" } as Record<TimeRange, string>,
    startWords: { "1h": "1 saat önce", "6h": "6 saat önce", "24h": "dün bu saat" } as Record<TimeRange, string>,
    latency: "Yanıt süresi", errors: "Hatalar", traffic: "Trafik",
    requests: (value: string) => `${value} istek`,
    latencyWarn: "En yavaş istekler her zamankinden geç dönüyor.", latencyOk: "En yavaş istekler bile normal sürede dönüyor.",
    errorsWarn: "Hatayla dönen istekler her zamankinden fazla.", errorsOk: "Hatayla dönen istekler normal seviyede.",
    trafficWarn: "Gelen istek sayısı normalin dışında.", trafficOk: "Gelen istek sayısı normal.",
    services: "Servis", rangeLabel: "Zaman aralığı", yesterday: "Dün bu saatte", incident: "Olay", started: "Başladı", status: "Durum",
    notFound: (name: string) => `“${name}” adında izlenen bir servis yok. Listeden bir servis seçin.`,
    error: (code: string) => `Servis ölçümleri alınamadı (${code}).`,
    ready: "İnceleme hazır, olaya bak", openIncident: "Açık olaya bak",
    loading: (title: string) => `${title} yükleniyor`, noServicesTitle: "Henüz izlenen servis yok.", noServices: "İlk servisiniz ölçüm göndermeye başladığında burada yanıt süresi, hatalar ve trafik görünür.", toSetup: "Kuruluma git", empty: "Bu aralıkta ölçüm yok.", emptyNext: "Servis ölçüm göndermiyorsa daha uzun bir aralık seçin ya da Kurulum sayfasına bakın.", normal: "Normal aralık", now: "şimdi",
    noYesterday: "Dün bu saatlerde ölçüm yok, karşılaştırma çizgisi çizilmedi.",
    dependencies: "Bağımlılıklar",
    deps: (callers: string[], callees: string[]) => `${callers.length ? `${callers.join(", ")} bu servisi çağırıyor` : "Bu servisi çağıran izlenen bir servis yok"}${callees.length ? `. Bu servis de ${callees.join(", ")} servisine bağlı.` : "."} Bu servisteki bir sorun, onu çağıran servisleri de etkileyebilir.`,
    recent: "Son olaylar", noRecent: "Son 24 saatte bu serviste olay yok.",
  },
  en: {
    head: { degraded: " is outside its normal.", healthy: " is working normally.", recovering: " is back to normal. The incident is still open.", unknown: " isn't sending measurements right now." },
    ranges: { "1h": "1 h", "6h": "6 h", "24h": "24 h" },
    rangeWords: { "1h": "Over the last hour", "6h": "Over the last 6 hours", "24h": "Over the last 24 hours" },
    startWords: { "1h": "1 hour ago", "6h": "6 hours ago", "24h": "this time yesterday" },
    latency: "Response time", errors: "Errors", traffic: "Traffic",
    requests: (value: string) => `${value} requests`,
    latencyWarn: "Even the slowest requests are coming back later than usual.", latencyOk: "Even the slowest requests come back in the usual time.",
    errorsWarn: "More requests are failing than usual.", errorsOk: "Failed requests are at their usual level.",
    trafficWarn: "Incoming requests are outside the usual range.", trafficOk: "Incoming requests are at their usual level.",
    services: "Service", rangeLabel: "Time range", yesterday: "Same time yesterday", incident: "Incident", started: "Started", status: "Status",
    notFound: (name: string) => `No watched service is called “${name}”. Pick one from the list.`,
    error: (code: string) => `Couldn't load the service measurements (${code}).`,
    ready: "Review ready, view incident", openIncident: "View open incident",
    loading: (title: string) => `Loading ${title.toLowerCase()}`, noServicesTitle: "No services are being watched yet.", noServices: "Once your first service starts sending measurements, its response time, errors and traffic appear here.", toSetup: "Go to setup", empty: "No measurements in this range.", emptyNext: "If the service isn't sending measurements, pick a longer range or check the Setup page.", normal: "Normal range", now: "now",
    noYesterday: "No measurements at this time yesterday, so there's no comparison line.",
    dependencies: "Dependencies",
    deps: (callers: string[], callees: string[]) => `${callers.length ? `${callers.join(", ")} ${callers.length === 1 ? "calls" : "call"} this service` : "No watched service calls this service"}${callees.length ? `. This service depends on ${callees.join(", ")}.` : "."} A problem here can also affect the services that call it.`,
    recent: "Recent incidents", noRecent: "No incidents in this service in the last 24 hours.",
  },
});

const ranges: Array<{ value: TimeRange; readonly label: string }> = (["1h", "6h", "24h"] as const).map((value) => ({ value, get label() { return copy().ranges[value]; } }));
const startWords = computed(() => copy().startWords);

interface ChartDef { key: string; count?: boolean; readonly title: string; metric: string; pick: (point: SeriesPoint) => number | null; format: (value: number) => string; note: (state: { warn: boolean }) => string }
const whole = (value: number) => Math.round(value).toLocaleString(intlLocale());
const charts: ChartDef[] = [
  { key: "latency", get title() { return copy().latency; }, metric: "http.server.duration", pick: (point) => point.p95, format: (value) => `${whole(value)} ms`, note: ({ warn }) => (warn ? copy().latencyWarn : copy().latencyOk) },
  { key: "errors", get title() { return copy().errors; }, metric: "http.server.error_rate", pick: (point) => (point.average === null ? null : point.average * 100), format: (value) => formatPercent(value), note: ({ warn }) => (warn ? copy().errorsWarn : copy().errorsOk) },
  { key: "traffic", count: true, get title() { return copy().traffic; }, metric: "http.server.request_count", pick: (point) => point.count, format: (value) => copy().requests(whole(value)), note: ({ warn }) => (warn ? copy().trafficWarn : copy().trafficOk) },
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
const serviceOptions = computed(() => services.value.map((item) => ({ value: item.name, label: item.glyph ? `${item.name} · ${item.glyph.label}` : item.name })));
function pickService(name: string) { if (name && name !== serviceName.value) void router.push({ name: "service", params: { name } }); }
const services = computed(() => overview.data?.services.map((item) => ({ name: item.service, glyph: serviceGlyph(item.status) })) ?? scope.services.map((name) => ({ name, glyph: null })));
const sentence = computed(() => serviceSentence({
  status: overviewService.value?.status ?? null,
  flagged: flagged.value.length,
  rangeLabel: copy().rangeWords[range.value],
  aboveUsual: Object.keys(data.value).length === 0 ? undefined : panels.value.filter((panel) => panel.state.warn).map((panel) => panel.title.toLocaleLowerCase(intlLocale())),
}));
// A name that is not a watched service shows only the not-found note, no empty charts or verdict.
// A new project has no service to pick yet; say so instead of showing an empty picker.
const noServices = computed(() => !serviceName.value && scope.loaded && !services.value.length);
const unknownService = computed(() => error.value === "telemetry_service_not_found" || (Boolean(overview.data) && scope.loaded && !overview.data!.services.some((item) => item.service === serviceName.value) && !scope.services.includes(serviceName.value)));
// The name is orange only while the service is outside its normal.
watch([serviceName, () => overviewService.value?.status, unknownService, sentence], ([name, status, unknown, line]) => {
  setPageHead(name && status && !unknown ? { parts: [{ text: name, off: status === "degraded" }, { text: copy().head[status] }], line } : null);
}, { immediate: true });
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
    const size = bucketMs[bucketFor[range.value]];
    charts.forEach((chart, index) => {
      const points = toPoints(chart, responses[index]!.series[0]?.points ?? []);
      next[chart.key] = chart.count ? finishedBuckets(points, size) : points;
    });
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
  <Teleport defer to="#dash-head-actions">
    <template v-if="serviceName && !unknownService">
      <SegmentedTabs v-model="range" :options="ranges" :label="copy().rangeLabel" />
      <button type="button" class="dash-btn dash-btn--secondary dash-btn--sm svc-compare" :aria-pressed="compare" @click="compare = !compare"><span class="svc-compare-swatch" aria-hidden="true" />{{ copy().yesterday }}</button>
    </template>
  </Teleport>

  <div v-if="noServices" class="dash-empty">
    <p><strong>{{ copy().noServicesTitle }}</strong></p>
    <p>{{ copy().noServices }}</p>
    <RouterLink class="dash-btn dash-btn--sm" :to="{ name: 'setup' }">{{ copy().toSetup }}</RouterLink>
  </div>
  <div v-else class="svc-head">
    <div class="svc-pick">
      <span id="svc-pick-label" class="sr-only">{{ copy().services }}</span>
      <SelectMenu :model-value="serviceName" :options="serviceOptions" labelledby="svc-pick-label" size="lg" @update:model-value="pickService" />
    </div>
    <template v-if="serviceName && !unknownService">
      <StatusGlyph :kind="glyph.kind" :label="glyph.label" />
      <span v-if="serviceRole(serviceName)" class="svc-role">{{ serviceRole(serviceName) }}</span>
    </template>
  </div>

  <section v-if="serviceName && unknownService" class="dash-panel" role="alert">
    <h2 class="svc-title">{{ serviceName }}</h2>
    <p class="dash-note">{{ copy().notFound(serviceName) }}</p>
  </section>
  <template v-else-if="serviceName">
    <p v-if="error" class="dash-notice dash-notice--error" role="alert">{{ copy().error(error) }}</p>
    <p v-if="openIncident" class="svc-summary" role="status">
      <RouterLink class="dash-link" :to="`/olaylar/${openIncident.id}`">{{ openIncident.analysis_status === 'complete' ? copy().ready : copy().openIncident }}</RouterLink>
    </p>
    <div class="svc-grid">
      <section v-for="panel in panels" :key="panel.key" class="dash-panel svc-panel" :aria-labelledby="`panel-${panel.key}`">
        <div class="svc-panel-head">
          <h2 :id="`panel-${panel.key}`">{{ panel.title }}</h2>
          <i v-if="loading && !panel.points.length" class="skeleton-line skeleton-line--inline" aria-hidden="true" />
          <StatusPill v-else :tone="panel.state.warn ? 'amber' : panel.points.length ? 'green' : 'grey'" :label="panel.state.label" />
        </div>
        <HoverChart v-if="panel.points.length" :points="panel.points" :start="chartWindow.start" :end="chartWindow.end" :band="panel.band" :flagged="flagged" :label="panel.title" :format="panel.format" :mark="decisionMark" :reference="panel.reference" :bucket-ms="bucketMs[bucketFor[range]]" />
        <LoadingSkeleton v-else-if="loading" variant="chart" :label="copy().loading(panel.title)" />
        <p v-else class="dash-note svc-empty">{{ copy().empty }} {{ copy().emptyNext }}</p>
        <div class="svc-axis" aria-hidden="true"><span>{{ startWords[range] }}</span><span v-if="panel.band">{{ copy().normal }}</span><span>{{ copy().now }}</span></div>
        <p v-if="panel.points.length" class="dash-note">{{ panel.note(panel.state) }}</p>
        <p v-if="panel.reference && !panel.reference.length && !referenceLoading" class="dash-note">{{ copy().noYesterday }}</p>
      </section>
    </div>
    <section v-if="callers.length || callees.length" class="dash-panel" aria-labelledby="deps-title">
      <h2 id="deps-title" class="svc-section-title">{{ copy().dependencies }}</h2>
      <div class="svc-chain">
        <template v-for="name in callers" :key="`in-${name}`"><RouterLink class="svc-chip" :to="{ name: 'service', params: { name } }">{{ name }}</RouterLink><span aria-hidden="true">→</span></template>
        <span class="svc-chip is-self">{{ serviceName }}</span>
        <template v-for="name in callees" :key="`out-${name}`"><span aria-hidden="true">→</span><RouterLink class="svc-chip" :to="{ name: 'service', params: { name } }">{{ name }}</RouterLink></template>
      </div>
      <p class="dash-note">{{ copy().deps(callers, callees) }}</p>
    </section>
    <section class="svc-recent" aria-labelledby="recent-title">
      <h2 id="recent-title" class="svc-section-title">{{ copy().recent }}</h2>
      <p v-if="!incidents.length" class="dash-note">{{ copy().noRecent }}</p>
      <table v-else class="dash-table">
        <thead><tr><th scope="col">{{ copy().incident }}</th><th scope="col">{{ copy().started }}</th><th scope="col">{{ copy().status }}</th></tr></thead>
        <tbody>
          <tr v-for="incident in incidents" :key="incident.id">
            <th scope="row"><RouterLink class="svc-incident" :to="`/olaylar/${incident.id}`">{{ incidentShortTitle(incident) }}</RouterLink></th>
            <td>{{ clock(incident.started_at) }}</td>
            <td><StatusPill :tone="incidentStatusTone(incident.status)" :label="statusLabel(incident.status)" /></td>
          </tr>
        </tbody>
      </table>
    </section>
  </template>
</template>

<style scoped>
.svc-head { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; }
.svc-pick { min-width: 260px; }
.svc-role { color: var(--color-muted); font-size: var(--text-base); }
.svc-title { margin: 0; color: var(--color-heading); font-size: var(--text-lg); font-weight: 600; }
.svc-summary { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 500; line-height: 1.5; }

.svc-compare[aria-pressed="true"] { border-color: var(--select-mark); background: var(--select-bg); color: var(--select-ink); }
.svc-compare-swatch { width: 16px; border-top: 2px dashed currentColor; }
.svc-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.svc-grid > :first-child { grid-column: 1 / -1; }
.svc-panel { align-content: start; gap: 10px; }
.svc-panel h2, .svc-section-title { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 600; }
.svc-panel-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
.svc-axis { display: flex; justify-content: space-between; color: var(--color-muted); font-size: var(--text-xs); }
.svc-empty { padding: 20px 0; }
.svc-chain { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; color: var(--color-muted); }
.svc-chip { padding: 4px 10px; border: 1px solid var(--color-line); border-radius: var(--radius-sm); background: var(--color-card); color: var(--color-ink); font-size: var(--text-sm); font-weight: 600; text-decoration: none; }
@media (hover: hover) { a.svc-chip:hover { border-color: var(--color-line-strong); } }
.svc-chip.is-self { border-color: var(--select-mark); background: var(--select-bg); color: var(--select-ink); }
.svc-recent { display: grid; gap: 12px; }
.svc-incident { color: var(--color-heading); text-decoration: none; }
@media (hover: hover) { .svc-incident:hover { color: var(--color-link); text-decoration: underline; } }
@media (max-width: 1100px) { .svc-grid { grid-template-columns: 1fr; } }
</style>
