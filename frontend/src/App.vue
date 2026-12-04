<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

import TrendChart from "./components/TrendChart.vue";
import SelectField from "./components/SelectField.vue";
import HomeDashboard from "./components/HomeDashboard.vue";
import SystemOverview from "./components/SystemOverview.vue";
import LoadingSkeleton from "./components/LoadingSkeleton.vue";
import IncidentWorkspace from "./components/IncidentWorkspace.vue";
import LandingPage from "./components/LandingPage.vue";
import ContactPage from "./components/ContactPage.vue";
import { dashboardState } from "./telemetry/dashboard-state";
import { getAggregates, getServices, getSystemOverview } from "./telemetry/service";
import type { MetricGroup, SystemOverviewResponse, TelemetryAggregateResponse, TelemetryPoint } from "./telemetry/types";
import { TelemetryApiError } from "./telemetry/types";
import { initialiseCsrf, login, logout, refresh } from "./auth";
import { demoServiceNames } from "./demo-activity";
import { analyzeIncident, createFaultExperiment, getAnomalies, getAnomaly, getFaultExperiments, getIncident, getIncidents, getTrace, repeatFaultExperiment, setIncidentStatus, stopFaultExperiment } from "./analysis/service";
import { activeFaults, detectorLabel, evidenceLabel, evidenceValue, faultRemainingSeconds, normalizedFaultDuration, reasonLabel, severityLabel } from "./analysis/state";
import type { Anomaly, FaultExperiment, IncidentDetail, IncidentSummary, TraceDetailResponse } from "./analysis/types";

const token = ref("");
const publicPage = ref(window.location.pathname === "/login" ? "login" : window.location.pathname === "/contact" ? "contact" : "landing");
const locale = ref<"tr" | "en">(window.localStorage.getItem("sentinel-public-locale") === "en" ? "en" : "tr");
// A saved choice wins; otherwise the first visit follows the operating system theme.
const savedPublicTheme = window.localStorage.getItem("sentinel-public-theme");
const publicTheme = ref<"light" | "dark">(
  savedPublicTheme === "dark" || savedPublicTheme === "light"
    ? savedPublicTheme
    : window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light",
);
watch(publicTheme, (value, previous) => { if (previous !== undefined) window.localStorage.setItem("sentinel-public-theme", value); document.querySelector('meta[name="theme-color"]')?.setAttribute("content", value === "dark" ? "#0b1422" : "#f8fafc"); }, { immediate: true });
const loginCopy = computed(() => locale.value === "tr" ? {
  title: "Giriş", identifier: "Kullanıcı adı veya e-posta", identifierPlaceholder: "Kullanıcı adınızı veya e-posta adresinizi girin", password: "Parola", passwordPlaceholder: "Parolanızı girin", show: "Göster", hide: "Gizle", submit: "Giriş yap", error: "Giriş yapılamadı. Bilgilerinizi kontrol edip tekrar deneyin.", back: "Ana sayfaya dön", showPassword: "Parolayı göster", hidePassword: "Parolayı gizle",
} : {
  title: "Sign in", identifier: "Username or email", identifierPlaceholder: "Enter your username or email address", password: "Password", passwordPlaceholder: "Enter your password", show: "Show", hide: "Hide", submit: "Sign in", error: "Sign in failed. Check your details and try again.", back: "Back to home", showPassword: "Show password", hidePassword: "Hide password",
});
function updatePublicMetadata(value: "tr" | "en") {
  document.documentElement.lang = value;
  document.title = publicPage.value === "contact"
    ? value === "tr" ? "SentinelAI · Erişim talebi" : "SentinelAI · Request access"
    : value === "tr" ? "SentinelAI · Servisleri izleyin, olayları inceleyin" : "SentinelAI · Monitor services, investigate incidents";
}
watch(locale, (value) => { window.localStorage.setItem("sentinel-public-locale", value); updatePublicMetadata(value); });
updatePublicMetadata(locale.value);
const currentUsername = ref("");
const currentRole = ref<"operator" | "developer" | "">("");
const userMenuOpen = ref(false);
const mobileNavOpen = ref(false);
const userMenuRoot = ref<HTMLElement | null>(null);
const identifier = ref(""); const password = ref(""); const showPassword = ref(false);
const services = ref<string[]>([]);
const selectedService = ref("");
const incidentServiceFilter = ref("*");
const range = ref<"1h" | "6h" | "24h">("1h");
const analysisRange = ref<"1h" | "6h" | "24h">("24h");
const response = ref<TelemetryAggregateResponse | null>(null);
const loading = ref(false);
const errorCode = ref("");
const overview = ref<SystemOverviewResponse | null>(null);
const overviewLoading = ref(false);
const overviewError = ref("");
type WorkspaceView = "home" | "overview" | "service" | "anomalies" | "incidents" | "faults";
const activeView = ref<WorkspaceView>("overview");
const analysisLoading = ref(false);
const analysisError = ref("");
const analysisLoaded = ref({ anomalies: false, incidents: false, faults: false });
const anomalies = ref<Anomaly[]>([]);
const incidents = ref<IncidentSummary[]>([]);
const selectedIncident = ref<IncidentDetail | null>(null);
const analysisWaitLong = ref(false);
const traceDetail = ref<TraceDetailResponse | null>(null);
const traceLoading = ref(false);
const traceError = ref("");
const selectedAnomaly = ref<Anomaly | null>(null);
const anomalySeverityCounts = computed(() => ({
  critical: anomalies.value.filter((item) => item.severity === "critical").length,
  warning: anomalies.value.filter((item) => item.severity === "warning").length,
  normal: anomalies.value.filter((item) => item.severity === "normal").length,
}));
const anomalyScoreDifference = computed(() => {
  if (selectedAnomaly.value?.score === null || selectedAnomaly.value?.score === undefined || selectedAnomaly.value.threshold === null) return null;
  return selectedAnomaly.value.score - selectedAnomaly.value.threshold;
});
const faultExperiments = ref<FaultExperiment[]>([]);
const faultClock = ref(Date.now());
let faultClockTimer: number | undefined;
const blockingFaultExperiments = computed(() => activeFaults(faultExperiments.value, faultClock.value));
const blockingFault = computed(() => blockingFaultExperiments.value[0] ?? null);
const analysisInitialLoading = computed(() => {
  if (!analysisLoading.value) return false;
  if (activeView.value === "anomalies") return !analysisLoaded.value.anomalies;
  if (activeView.value === "incidents") return !analysisLoaded.value.incidents;
  if (activeView.value === "faults") return !analysisLoaded.value.faults;
  return false;
});
const faultType = ref("high_latency");
const faultDuration = ref<number | string>(60);
const faultValue = ref(750);
const probabilityFault = computed(() => ["error_burst", "task_failure"].includes(faultType.value));
watch(faultType, (type) => { faultValue.value = ["error_burst", "task_failure"].includes(type) ? 100 : type === "cpu_spike" ? 400 : type === "database_load" ? 50 : type === "memory_pressure" ? 32 : 750; });
const faultDurationError = computed(() => normalizedFaultDuration(faultDuration.value) === null ? "Süre 15–600 arasında tam sayı olmalıdır." : "");
const faultTypeHelp = computed(() => ({
  high_latency: "Servis yanıtlarını belirlediğiniz süre kadar yavaşlatır.",
  error_burst: "İsteklerin belirlediğiniz oran kadarının hata vermesini sağlar.",
  database_slowdown: "Database sorgularına kontrollü gecikme ekler.",
  queue_backlog: "Worker’ın işleme hızını düşürerek Queue içinde iş biriktirir.",
  cpu_spike: "İşlemciyi belirlenen süre boyunca gerçekten çalıştırır.",
  database_load: "inventory-api üzerinde ek salt okunur sorgular çalıştırır.",
  memory_pressure: "Servis belleğinde sınırlı alan ayırarak bellek kullanımını yükseltir.",
  task_failure: "reporting-worker işlerini başarısız kılar ve görev hatasını ölçer.",
} as Record<string, string>)[faultType.value] ?? "");
const navigationItems: Array<{ view: WorkspaceView; label: string }> = [
  { view: "overview", label: "Genel durum" },
  { view: "service", label: "Servisler" },
  { view: "incidents", label: "Olaylar" },
];
const currentPage = computed(() => navigationItems.find((item) => item.view === activeView.value) ?? { label: "Kullanım rehberi" });

const rangeHours = computed(() => Number.parseInt(range.value, 10));
const hasToken = computed(() => Boolean(token.value));
const hasData = computed(() => Boolean(response.value?.points.length));
const partialGroups = computed(() => {
  if (!response.value) return [] as MetricGroup[];
  return (Object.keys(response.value.availability) as MetricGroup[]).filter((key) => !response.value?.availability[key]);
});
const viewState = computed(() => dashboardState({
  loading: loading.value,
  errorCode: errorCode.value,
  services: services.value,
  response: response.value,
}));
const serviceOptions = computed(() => (services.value.length ? services.value : [...demoServiceNames]).map((service) => ({ label: service, value: service })));
const rangeOptions = [
  { label: "Son 1 saat", value: "1h" },
  { label: "Son 6 saat", value: "6h" },
  { label: "Son 24 saat", value: "24h" },
];

function scope() {
  const end = new Date();
  const start = new Date(end.getTime() - rangeHours.value * 60 * 60 * 1000);
  return { environment: "local" as const, service: selectedService.value, start: start.toISOString(), end: end.toISOString() };
}

function analysisBaseScope() {
  const end = new Date();
  const hours = Number.parseInt(analysisRange.value, 10);
  const start = new Date(end.getTime() - hours * 60 * 60 * 1000);
  return { environment: "local" as const, service: selectedService.value, start: start.toISOString(), end: end.toISOString() };
}

function analysisScope() {
  return { ...analysisBaseScope(), limit: "200" };
}
function incidentScope() {
  return { ...analysisBaseScope(), service: incidentServiceFilter.value, limit: "100" };
}
function dashboardAnalysisScope() { return { ...scope(), limit: "200" }; }

function analysisErrorMessage(code: string) {
  return ({
    validation_failed: "Gönderilen analiz parametreleri geçerli değil",
    fault_duration_invalid: "Deney süresi 15–600 saniye arasında tam sayı olmalıdır",
    fault_experiment_conflict: "Bu serviste aktif veya recovery döneminde bir fault bulunuyor",
    request_failed: "Analiz servisine ulaşılamadı",
  } as Record<string, string>)[code] ?? code;
}

function statusLabel(status: string) {
  return ({
    pending: "bekliyor",
    active: "aktif",
    recovering: "toparlanıyor",
    completed: "tamamlandı",
    stopped: "durduruldu",
    failed: "başarısız",
  } as Record<string, string>)[status] ?? status;
}

function faultCountdownLabel(experiment: FaultExperiment) {
  const remaining = faultRemainingSeconds(experiment, faultClock.value);
  if (remaining === null) return "";
  if (remaining === 0) return "durum güncelleniyor";
  return experiment.status === "recovering" ? `${remaining} sn sonra yeniden kullanılabilir` : `${remaining} sn kaldı`;
}

function faultTypeLabel(type: string) {
  return ({ high_latency: "yüksek gecikme", error_burst: "hata patlaması", database_slowdown: "veritabanı yavaşlaması", queue_backlog: "kuyruk birikmesi", cpu_spike: "işlemci yükü", database_load: "veritabanı sorgu yükü", memory_pressure: "bellek baskısı", task_failure: "görev hatası" } as Record<string, string>)[type] ?? type;
}

function values(metric: string, field: keyof TelemetryPoint = "average") {
  return (response.value?.points ?? []).filter((point) => point.metric === metric).map((point) => Number(point[field]));
}

function anomalyMarkerIndexes(metric: string) {
  const anomalyWindows = new Set(anomalies.value.map((item) => new Date(item.window_start).getTime()));
  return (response.value?.points ?? []).filter((point) => point.metric === metric).map((point, index) => {
    const timestamp = new Date(point.timestamp); timestamp.setUTCMinutes(timestamp.getUTCMinutes() - (timestamp.getUTCMinutes() % 5), 0, 0);
    return anomalyWindows.has(timestamp.getTime()) ? index : -1;
  }).filter((index) => index >= 0);
}

function latest(metric: string, field: keyof TelemetryPoint = "average") {
  const series = values(metric, field);
  return series.length ? series.at(-1)?.toFixed(field === "p95" || field === "p99" ? 0 : 1) ?? "—" : "—";
}

function latestWhole(metric: string) {
  const series = values(metric, "last");
  return series.length ? Math.round(series.at(-1) ?? 0).toString() : "—";
}

const queueSourceLabel = computed(() => selectedService.value ? `${selectedService.value} Queue` : "Servis Queue verisi");

function latestSampleCount(metric: string) {
  const series = (response.value?.points ?? []).filter((point) => point.metric === metric);
  const latestTimestamp = series.at(-1)?.timestamp;
  if (!latestTimestamp) return "—";
  return series.filter((point) => point.timestamp === latestTimestamp).reduce((total, point) => total + point.count, 0).toString();
}

function metricEventTotal(metric: string) {
  return (response.value?.points ?? [])
    .filter((point) => point.metric === metric)
    .reduce((total, point) => total + point.count, 0);
}

const queueDepth = computed(() => {
  const raw = values("queue.depth", "last").at(-1);
  return raw === undefined ? null : Math.round(raw);
});
const queuedWorkCount = computed(() => metricEventTotal("queue.enqueue_rate"));
const completedWorkCount = computed(() => metricEventTotal("queue.dequeue_rate"));
const failedWorkCount = computed(() => metricEventTotal("queue.failed_task_count"));
const queueStateDescription = computed(() => {
  if (queueDepth.value === null) return "Bu servis için seçili zaman aralığında Queue ölçümü bulunmuyor.";
  if (queueDepth.value > 0) return `${queueDepth.value} iş worker tarafından işlenmeyi bekliyor. Worker işleri tamamladıkça bu sayı azalır.`;
  if (completedWorkCount.value > 0) return "Bekleyen iş yok. Worker bu zaman aralığında aldığı işleri tamamladı.";
  return "Bekleyen iş yok. Yeni bir kayıt oluşturulduğunda Queue akışı burada görünür.";
});
const queueAgeDescription = computed(() => {
  const age = values("queue.oldest_message_age", "last").at(-1);
  if (age !== undefined) return `En eski gözlemlenen bekleme: ${age.toFixed(1)} saniye.`;
  return "Bekleme yaşı bu servis tarafından henüz ölçülmedi.";
});

async function withFreshAccess<T>(operation: (accessToken: string) => Promise<T>): Promise<T> {
  try {
    return await operation(token.value);
  } catch (error) {
    if (!(error instanceof TelemetryApiError) || error.status !== 401) throw error;
    const session = await refresh();
    token.value = session.access;
    window.history.replaceState(null, "", "/app");
    currentUsername.value = session.user.username;
    currentRole.value = session.user.role;
    return operation(token.value);
  }
}

async function loadDashboard() {
  if (!token.value || !selectedService.value) return;
  loading.value = true;
  errorCode.value = "";
  try {
    response.value = await withFreshAccess((accessToken) => getAggregates(accessToken, scope()));
    anomalies.value = (await withFreshAccess((accessToken) => getAnomalies(accessToken, dashboardAnalysisScope()))).results;
  } catch (error) {
    response.value = null;
    errorCode.value = error instanceof TelemetryApiError ? error.code : "request_failed";
  } finally {
    loading.value = false;
  }
}

async function loadAnomalies() {
  if (!selectedService.value) return;
  analysisLoading.value = true; analysisError.value = ""; selectedAnomaly.value = null;
  try { anomalies.value = (await withFreshAccess((accessToken) => getAnomalies(accessToken, analysisScope()))).results; }
  catch (error) { anomalies.value = []; analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { analysisLoaded.value.anomalies = true; analysisLoading.value = false; }
}
async function openAnomaly(id: string) {
  analysisLoading.value = true;
  try { selectedAnomaly.value = (await withFreshAccess((accessToken) => getAnomaly(accessToken, id))).anomaly; }
  catch (error) { analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { analysisLoading.value = false; }
}
async function loadIncidents() {
  analysisLoading.value = true; analysisError.value = ""; selectedIncident.value = null;
  try { incidents.value = (await withFreshAccess((accessToken) => getIncidents(accessToken, incidentScope()))).results; }
  catch (error) { incidents.value = []; analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { analysisLoaded.value.incidents = true; analysisLoading.value = false; }
}
async function openIncident(id: string) {
  if (selectedIncident.value?.id !== id) { traceDetail.value = null; traceError.value = ""; }
  analysisLoading.value = true; analysisError.value = "";
  try { selectedIncident.value = (await withFreshAccess((accessToken) => getIncident(accessToken, id, incidentServiceFilter.value))).incident; }
  catch (error) { analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { analysisLoading.value = false; }
}
async function inspectTrace(traceId: string, observedAt: string) {
  traceLoading.value = true; traceError.value = ""; traceDetail.value = null;
  try { traceDetail.value = await withFreshAccess((accessToken) => getTrace(accessToken, traceId, observedAt)); }
  catch (error) { traceError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { traceLoading.value = false; }
}
async function changeIncidentStatus(status: "investigating" | "resolved") {
  if (!selectedIncident.value) return;
  analysisLoading.value = true; analysisError.value = "";
  try {
    selectedIncident.value = (await withFreshAccess((accessToken) => setIncidentStatus(accessToken, selectedIncident.value!.id, incidentServiceFilter.value, status))).incident;
    incidents.value = (await withFreshAccess((accessToken) => getIncidents(accessToken, incidentScope()))).results;
  } catch (error) { analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { analysisLoading.value = false; }
}
async function requestIncidentAnalysis() {
  if (!selectedIncident.value) return;
  analysisLoading.value = true; analysisError.value = "";
  const id = selectedIncident.value.id;
  try {
    await withFreshAccess((accessToken) => analyzeIncident(accessToken, id, incidentServiceFilter.value));
    await openIncident(id);
  } catch (error) { analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { analysisLoading.value = false; }
}
watch([activeView, () => selectedIncident.value?.id, () => selectedIncident.value?.analysis?.status, token],
  ([view, id, status, access], _previous, onCleanup) => {
    analysisWaitLong.value = false;
    if (view !== "incidents" || !id || status !== "pending" || !access) return;
    let cancelled = false;
    let attempts = 0;
    let timer: number | undefined;
    const poll = async () => {
      try {
        const detail = await withFreshAccess((accessToken) => getIncident(accessToken, id, incidentServiceFilter.value));
        if (!cancelled && selectedIncident.value?.id === id) selectedIncident.value = detail.incident;
      } catch {
        // Keep the last visible result; a later poll may succeed.
      }
      if (cancelled || selectedIncident.value?.id !== id || selectedIncident.value.analysis?.status !== "pending") return;
      attempts += 1;
      if (attempts >= 30) { analysisWaitLong.value = true; return; }
      timer = window.setTimeout(poll, 3000);
    };
    timer = window.setTimeout(poll, 3000);
    onCleanup(() => { cancelled = true; if (timer !== undefined) window.clearTimeout(timer); });
  });
async function loadFaults() {
  if (!selectedService.value) return;
  analysisLoading.value = true; analysisError.value = "";
  try { faultExperiments.value = (await withFreshAccess((accessToken) => getFaultExperiments(accessToken, analysisScope()))).results; }
  catch (error) { faultExperiments.value = []; analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; }
  finally { analysisLoaded.value.faults = true; analysisLoading.value = false; }
}
function faultParameters() {
  if (probabilityFault.value) return { error_probability: Math.min(1, Math.max(0.05, faultValue.value / 100)) };
  if (faultType.value === "cpu_spike") return { burn_ms: faultValue.value };
  if (faultType.value === "database_load") return { query_count: faultValue.value };
  if (faultType.value === "memory_pressure") return { memory_mb: faultValue.value };
  return { delay_ms: faultValue.value };
}
async function createFault() {
  const duration = normalizedFaultDuration(faultDuration.value);
  if (duration === null) {
    analysisError.value = "fault_duration_invalid";
    return;
  }
  analysisLoading.value = true; analysisError.value = "";
  try {
    await withFreshAccess((accessToken) => createFaultExperiment(accessToken, { environment: "local", service: selectedService.value, fault_type: faultType.value, duration_seconds: duration, parameters: faultParameters(), seed: 42 }));
    await loadFaults(); await loadSystemOverview();
  } catch (error) { analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; analysisLoading.value = false; }
}
async function stopFault(id: string) { analysisLoading.value = true; try { await withFreshAccess((accessToken) => stopFaultExperiment(accessToken, id)); await loadFaults(); await loadSystemOverview(); } catch (error) { analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; analysisLoading.value = false; } }
async function repeatFault(id: string) { analysisLoading.value = true; try { await withFreshAccess((accessToken) => repeatFaultExperiment(accessToken, id)); await loadFaults(); } catch (error) { analysisError.value = error instanceof TelemetryApiError ? error.code : "request_failed"; analysisLoading.value = false; } }
async function switchView(view: WorkspaceView) {
  const viewChanged = activeView.value !== view;
  activeView.value = view;
  mobileNavOpen.value = false;
  userMenuOpen.value = false;
  await nextTick();
  if (viewChanged) window.scrollTo({ top: 0, behavior: "smooth" });
  if (view === "home" || view === "overview") await loadSystemOverview();
  if (view === "service") await loadDashboard();
  if (view === "anomalies") await loadAnomalies();
  if (view === "incidents") await loadIncidents();
  if (view === "faults") await loadFaults();
}
async function loadSystemOverview() {
  if (!token.value) return;
  overviewLoading.value = true;
  overviewError.value = "";
  try {
    overview.value = await withFreshAccess((accessToken) => getSystemOverview(accessToken));
  } catch (error) {
    overview.value = null;
    overviewError.value = error instanceof TelemetryApiError ? error.code : "request_failed";
  } finally {
    overviewLoading.value = false;
  }
}

function selectService(value: string) {
  selectedService.value = value;
  void switchView(activeView.value);
}
function selectIncidentService(value: string) {
  incidentServiceFilter.value = value;
  void loadIncidents();
}

function inspectOverviewService(service: string) {
  selectedService.value = service;
  void switchView("service");
}

function selectRange(value: string) {
  range.value = value as "1h" | "6h" | "24h";
  void switchView(activeView.value);
}

function selectAnalysisRange(value: string) {
  analysisRange.value = value as "1h" | "6h" | "24h";
  void switchView(activeView.value);
}

async function continueWithToken() {
  errorCode.value = "";
  loading.value = true;
  try {
    const session = await login(identifier.value, password.value);
    token.value = session.access;
    currentUsername.value = session.user.username;
    currentRole.value = session.user.role;
    const discovered = await getServices(token.value, "local");
    services.value = discovered.services;
    selectedService.value = discovered.services[0] ?? "orders-api";
    if (discovered.services.length) await loadDashboard();
    await loadSystemOverview();
  } catch (error) {
    token.value = "";
    currentRole.value = "";
    errorCode.value = error instanceof TelemetryApiError ? error.code : "request_failed";
  } finally {
    loading.value = false;
  }
}
async function restoreSession() { await initialiseCsrf(); try { const session = await refresh(); token.value = session.access; window.history.replaceState(null, "", "/app"); currentUsername.value = session.user.username; currentRole.value = session.user.role; const discovered = await getServices(token.value, "local"); services.value = discovered.services; selectedService.value = discovered.services[0] ?? "orders-api"; if (discovered.services.length) await loadDashboard(); await loadSystemOverview(); } catch { token.value = ""; currentUsername.value = ""; currentRole.value = ""; } }
function handleUserMenuOutside(event: PointerEvent) {
  if (!userMenuOpen.value) return;
  if (event.target instanceof Node && userMenuRoot.value?.contains(event.target)) return;
  userMenuOpen.value = false;
}
function handleGlobalKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") { userMenuOpen.value = false; mobileNavOpen.value = false; }
}

async function signOut() { userMenuOpen.value = false; await logout(); token.value = ""; currentUsername.value = ""; currentRole.value = ""; response.value = null; services.value = []; publicPage.value = "landing"; window.history.replaceState(null, "", "/"); }
onMounted(() => {
  document.addEventListener("pointerdown", handleUserMenuOutside);
  document.addEventListener("keydown", handleGlobalKeydown);
  faultClockTimer = window.setInterval(() => { faultClock.value = Date.now(); }, 1000);
  void restoreSession();
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", handleUserMenuOutside);
  document.removeEventListener("keydown", handleGlobalKeydown);
  if (faultClockTimer !== undefined) window.clearInterval(faultClockTimer);
});
</script>

<template>
  <LandingPage v-if="!hasToken && publicPage === 'landing'" :locale="locale" :theme="publicTheme" @change-locale="locale = $event" @toggle-theme="publicTheme = publicTheme === 'light' ? 'dark' : 'light'" />
  <ContactPage v-else-if="!hasToken && publicPage === 'contact'" :locale="locale" :theme="publicTheme" @change-locale="locale = $event" @toggle-theme="publicTheme = publicTheme === 'light' ? 'dark' : 'light'" />
  <main v-else-if="!hasToken" class="login-scene grid min-h-screen place-items-center overflow-hidden p-6 antialiased">
    <div class="login-scene-shapes" aria-hidden="true"><span v-for="shape in 9" :key="shape"></span></div>
    <section class="login-card relative w-full max-w-[550px] rounded-[24px] border border-white/85 bg-[#ffffff] px-[46px] pt-[50px] pb-[46px] shadow-[0_24px_70px_rgba(8, 18, 31, .3)] max-sm:px-7 max-sm:py-11" aria-labelledby="login-title">
      <a href="/" class="flex items-center justify-center gap-3 text-[40px] leading-none font-extrabold tracking-[-.07em] text-[#1c3b62] max-sm:text-[32px]" aria-label="SentinelAI ana sayfa"><img :src="'/sentinelai-mark.svg'" class="h-11 w-11 shrink-0 max-sm:h-9 max-sm:w-9" alt="" /><span>sentinel<span class="text-sentinel-accent">AI</span></span></a>
      <h1 id="login-title" class="mt-[46px] mb-[30px] text-[30px] font-medium tracking-[-.045em] text-[#353b42]">{{ loginCopy.title }}</h1>
      <form class="grid gap-2" @submit.prevent="continueWithToken">
        <label class="grid gap-[7px] text-sm font-semibold text-[#5c646e]" for="identifier">{{ loginCopy.identifier }}
          <input id="identifier" v-model="identifier" class="min-h-[52px] w-full rounded-lg border border-[#bfc4ca] bg-white px-3.5 text-[15px] text-[#1a2533] placeholder:text-[#88919b] outline-offset-2 focus:border-sentinel-accent focus:ring-3 focus:ring-sentinel-accent/15 focus:outline-none" type="text" autocomplete="username" :placeholder="loginCopy.identifierPlaceholder" required autofocus />
        </label>
        <label class="grid gap-[7px] text-sm font-semibold text-[#5c646e]" for="password">{{ loginCopy.password }}</label>
        <div class="relative">
          <input id="password" v-model="password" class="min-h-[52px] w-full rounded-lg border border-[#bfc4ca] bg-white py-0 pr-[76px] pl-3.5 text-[15px] text-[#1a2533] placeholder:text-[#88919b] outline-offset-2 focus:border-sentinel-accent focus:ring-3 focus:ring-sentinel-accent/15 focus:outline-none" :type="showPassword ? 'text' : 'password'" autocomplete="current-password" :placeholder="loginCopy.passwordPlaceholder" required />
          <button class="absolute top-1/2 right-[7px] min-h-[34px] -translate-y-1/2 rounded-md border-0 bg-transparent px-2 text-xs font-bold text-[#3e536d]" type="button" :aria-label="showPassword ? loginCopy.hidePassword : loginCopy.showPassword" @click="showPassword = !showPassword">{{ showPassword ? loginCopy.hide : loginCopy.show }}</button>
        </div>
        <button class="mt-[13px] min-h-[52px] rounded-lg border border-sentinel-primary bg-sentinel-primary px-4 text-[15px] font-semibold text-white transition-colors hover:bg-[#17375e] disabled:cursor-wait disabled:opacity-65" :disabled="loading">{{ loginCopy.submit }}</button>
      </form>
      <p v-if="errorCode" class="mt-3.5 text-[13px] text-[#85302d]" role="alert">{{ loginCopy.error }}</p>
      <a href="/" class="mt-7 inline-block text-sm font-semibold text-[#2463a6] underline decoration-[#a2aebc] underline-offset-4">{{ loginCopy.back }}</a>
    </section>
  </main>

  <div v-else class="portal-shell">
    <aside class="portal-sidebar">
      <div class="portal-sidebar-top">
        <button type="button" class="portal-brand" aria-label="Genel duruma git" @click="switchView('overview')"><img :src="'/sentinelai-mark.svg'" class="mr-2 h-8 w-8 shrink-0" alt="" />sentinel<span>AI</span></button>
        <button type="button" class="portal-menu-toggle" aria-controls="portal-navigation" :aria-expanded="mobileNavOpen" @click="mobileNavOpen = !mobileNavOpen">{{ mobileNavOpen ? 'Menüyü kapat' : 'Menü' }}</button>
      </div>
      <nav id="portal-navigation" class="portal-nav" :class="{ 'portal-nav--mobile-closed': !mobileNavOpen }" aria-label="Ana navigasyon">
        <button v-for="item in navigationItems" :key="item.view" :class="{ active: activeView === item.view }" :aria-current="activeView === item.view ? 'page' : undefined" @click="switchView(item.view)">{{ item.label }}</button>
      </nav>
    </aside>
    <section class="portal-stage" id="dashboard">
      <header class="portal-header">
        <div class="portal-page-context"><strong>{{ currentPage.label }}</strong></div>
        <button type="button" class="portal-help-link" :aria-current="activeView === 'home' ? 'page' : undefined" @click="switchView('home')">Nasıl kullanılır?</button>
        <div ref="userMenuRoot" class="portal-user-menu">
          <button type="button" class="portal-user-trigger" aria-label="Kullanıcı menüsü" :aria-expanded="userMenuOpen" @click="userMenuOpen = !userMenuOpen">
            <span class="portal-user-avatar" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="8" r="3.5"/><path d="M5.5 20c.6-4 3-6 6.5-6s5.9 2 6.5 6"/></svg>
            </span>
            <svg class="portal-user-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m7 10 5 5 5-5"/></svg>
          </button>
          <div v-if="userMenuOpen" class="portal-user-dropdown">
            <div><span>{{ currentRole === 'developer' ? 'Geliştirici' : 'Operatör' }}</span><strong>{{ currentUsername }}</strong></div>
            <button type="button" @click="signOut">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M10 5H5v14h5M14 8l4 4-4 4M8 12h10"/></svg>
              Çıkış yap
            </button>
          </div>
        </div>
      </header>
      <main class="portal-main">
      <div class="dashboard-content">
        <HomeDashboard v-if="activeView === 'home'" :overview="overview" :loading="overviewLoading" :error="overviewError" @navigate="switchView" />
        <SystemOverview v-if="activeView === 'overview'" :overview="overview" :loading="overviewLoading" :error="overviewError" @refresh="loadSystemOverview" @inspect-service="inspectOverviewService" @inspect-incidents="switchView('incidents')" />
        <section v-if="['anomalies','incidents','faults'].includes(activeView)" class="scope-bar" aria-label="Analiz kapsamı">
          <label v-if="activeView === 'incidents'">Servis<SelectField :model-value="incidentServiceFilter" :options="[{ label: 'Tüm servisler', value: '*' }, ...serviceOptions]" @update:model-value="selectIncidentService" /></label>
          <label v-else>Servis<SelectField :model-value="selectedService" :options="serviceOptions" placeholder="Servis seçin" @update:model-value="selectService" /></label>
          <label>Zaman aralığı<SelectField :model-value="analysisRange" :options="rangeOptions" @update:model-value="selectAnalysisRange" /></label>
          <button class="secondary-button" :disabled="analysisLoading" @click="switchView(activeView)">Yenile</button>
        </section>

        <IncidentWorkspace v-if="activeView === 'incidents' && !analysisInitialLoading" :incidents="incidents" :selected="selectedIncident" :busy="analysisLoading" :analysis-wait-long="analysisWaitLong" :trace-detail="traceDetail" :trace-loading="traceLoading" :trace-error="traceError" @inspect="openIncident" @change-status="changeIncidentStatus" @analyze="requestIncidentAnalysis" @refresh-detail="selectedIncident && openIncident(selectedIncident.id)" @inspect-trace="inspectTrace" />
        <p v-if="analysisError && activeView !== 'service'" class="notice notice--error" role="alert">{{ analysisErrorMessage(analysisError) }}.</p>
        <div v-if="analysisLoading && !analysisInitialLoading && activeView !== 'service'" class="refresh-indicator" role="status">Veriler güncelleniyor</div>
        <LoadingSkeleton v-if="analysisInitialLoading && activeView !== 'service'" variant="analysis" />

        <section v-if="activeView === 'anomalies' && !analysisInitialLoading" class="analysis-grid" :aria-busy="analysisLoading">
          <article class="panel analysis-list">
            <header class="analysis-panel-header">
              <div><h2>Anomaly kayıtları</h2><p>Detector tarafından normal dışı bulunan beş dakikalık ölçüm dönemleri.</p></div>
              <span>{{ anomalies.length }} kayıt</span>
            </header>
            <div v-if="anomalies.length" class="anomaly-summary" aria-label="Anomaly önem dağılımı">
              <span><strong>{{ anomalySeverityCounts.critical }}</strong> kritik</span>
              <span><strong>{{ anomalySeverityCounts.warning }}</strong> uyarı</span>
              <span><strong>{{ anomalySeverityCounts.normal }}</strong> normal</span>
            </div>
            <p v-if="!anomalies.length" class="empty-state">Bu kapsamda anomaly kararı bulunmuyor. Servisi veya zaman aralığını değiştirerek yeniden deneyebilirsiniz.</p>
            <button v-for="item in anomalies" :key="item.id" class="record-row anomaly-record" :class="{ 'record-row--selected': selectedAnomaly?.id === item.id }" :aria-pressed="selectedAnomaly?.id === item.id" @click="openAnomaly(item.id)">
              <span class="anomaly-record-main">
                <strong>{{ item.service }}</strong>
                <small>{{ severityLabel(item.severity) }} önem düzeyi · Skor {{ item.score?.toFixed(3) ?? '—' }}</small>
                <small>{{ new Date(item.window_start).toLocaleString('tr-TR') }}</small>
                <small>{{ detectorLabel(item.detector_type) }}<template v-if="item.reasons.length"> · {{ item.reasons.map(reasonLabel).join(' ') }}</template></small>
              </span>
            </button>
          </article>
          <article class="panel anomaly-detail-panel">
            <header class="analysis-panel-header">
              <div><h2>Kayıt ayrıntısı</h2><p>Bu kararın neden verildiğini score, threshold ve gerçek servis ölçümleriyle inceleyin.</p></div>
              <span v-if="selectedAnomaly">{{ detectorLabel(selectedAnomaly.detector_type) }}</span>
            </header>
            <p v-if="!selectedAnomaly" class="empty-state">Ayrıntılarını ve karar kanıtlarını incelemek için soldan bir anomaly kaydı seçin.</p>
            <template v-else>
              <div class="anomaly-decision" :class="`anomaly-decision--${selectedAnomaly.severity}`">
                <div><span>Karar</span><strong>{{ severityLabel(selectedAnomaly.severity) }} anomaly</strong></div>
                <p v-if="anomalyScoreDifference !== null">Normalize score, karar threshold değerinin <strong>{{ Math.abs(anomalyScoreDifference).toFixed(3) }}</strong> {{ anomalyScoreDifference >= 0 ? 'üzerinde' : 'altında' }}.</p>
              </div>
              <dl class="detail-list anomaly-detail-list">
                <div><dt>Servis ve ölçüm dönemi</dt><dd>{{ selectedAnomaly.service }}<small>{{ new Date(selectedAnomaly.window_start).toLocaleString('tr-TR') }}</small></dd></div>
                <div><dt>Detector</dt><dd>{{ detectorLabel(selectedAnomaly.detector_type) }}<small>{{ selectedAnomaly.detector_version }}</small></dd></div>
                <div><dt>Normalize score / threshold</dt><dd>{{ selectedAnomaly.score?.toFixed(4) ?? '—' }} / {{ selectedAnomaly.threshold?.toFixed(4) ?? '—' }}</dd></div>
                <div><dt>Ham score / threshold</dt><dd>{{ selectedAnomaly.raw_score?.toFixed(4) ?? '—' }} / {{ selectedAnomaly.raw_threshold?.toFixed(4) ?? '—' }}</dd></div>
              </dl>
              <section class="decision-reasons">
                <h3>Bu karar neden oluştu?</h3>
                <p v-if="!selectedAnomaly.reasons.length">Detector bu kayıt için ek bir neden açıklaması üretmedi.</p>
                <ul v-else><li v-for="reason in selectedAnomaly.reasons" :key="reason">{{ reasonLabel(reason) }}</li></ul>
              </section>
              <section class="evidence-section">
                <h3>Telemetry kanıtları</h3>
                <p>Kararın verildiği beş dakikalık dönemde servisten alınan gerçek ölçümler.</p>
                <div class="evidence-grid"><div v-for="(value,key) in selectedAnomaly.evidence" :key="key"><span>{{ evidenceLabel(String(key)) }}</span><strong>{{ evidenceValue(String(key), value) }}</strong></div></div>
              </section>
            </template>
          </article>
        </section>

        <section v-if="activeView === 'faults' && !analysisInitialLoading" class="fault-workspace" :aria-busy="analysisLoading">
          <div v-if="blockingFault" class="fault-current" role="status">
            <div>
              <span>{{ blockingFault.status === 'recovering' ? 'Servis toparlanıyor' : 'Deney çalışıyor' }}</span>
              <strong>{{ blockingFault.service }} · {{ faultTypeLabel(blockingFault.fault_type) }}</strong>
              <p>{{ blockingFault.status === 'recovering' ? 'Yeni bir deney başlatmadan önce servisin normal duruma dönmesi bekleniyor.' : 'Kontrollü fault şu anda seçili servise uygulanıyor.' }}</p>
            </div>
            <b>{{ faultCountdownLabel(blockingFault) }}</b>
          </div>
          <article class="panel fault-create-panel">
            <header><div><h2>Yeni fault deneyi</h2><p>Yerel serviste kontrollü bir sorun oluşturun ve Detector’ın tepkisini ölçün.</p></div></header>
            <div class="fault-type-help"><strong>{{ faultTypeLabel(faultType) }}</strong><span>{{ faultTypeHelp }}</span></div>
            <div class="fault-form">
              <label>Fault türü<SelectField :model-value="faultType" :options="[{ label: 'Yüksek gecikme', value: 'high_latency' }, { label: 'Hata patlaması', value: 'error_burst' }, { label: 'Veritabanı yavaşlaması', value: 'database_slowdown' }, { label: 'Kuyruk birikmesi', value: 'queue_backlog' }, { label: 'İşlemci yükü', value: 'cpu_spike' }, { label: 'Veritabanı sorgu yükü', value: 'database_load' }, { label: 'Bellek baskısı', value: 'memory_pressure' }, { label: 'Görev hatası', value: 'task_failure' }]" @update:model-value="faultType = $event" /></label>
              <label>Süre <span>15–600 saniye</span><input v-model.number="faultDuration" type="number" min="15" max="600" step="1" :aria-invalid="Boolean(faultDurationError)" aria-describedby="fault-duration-error" /><small v-if="faultDurationError" id="fault-duration-error" class="fault-field-error">{{ faultDurationError }}</small></label>
              <label>{{ probabilityFault ? 'Hata oranı' : faultType === 'cpu_spike' ? 'İşlemci çalışma süresi' : faultType === 'database_load' ? 'Ek sorgu sayısı' : faultType === 'memory_pressure' ? 'Ayrılacak bellek' : 'Eklenecek gecikme' }} <span>{{ probabilityFault ? 'yüzde' : faultType === 'database_load' ? 'sorgu' : faultType === 'memory_pressure' ? 'MB' : 'milisaniye' }}</span><input v-model.number="faultValue" type="number" :min="probabilityFault ? 5 : faultType === 'database_load' ? 10 : faultType === 'memory_pressure' ? 8 : 50" :max="probabilityFault ? 100 : faultType === 'cpu_spike' ? 1000 : faultType === 'database_load' ? 100 : faultType === 'memory_pressure' ? 64 : 5000" /></label>
              <button class="primary-button fault-start-button" :disabled="analysisLoading || Boolean(blockingFault) || Boolean(faultDurationError)" @click="createFault">{{ blockingFault ? 'Toparlanma bekleniyor' : 'Deneyi başlat' }}</button>
            </div>
            <p class="fault-safety-note">Deney belirlenen süre sonunda otomatik durur. Ardından servis için iki dakikalık toparlanma süresi başlar.</p>
          </article>
          <article class="panel fault-history">
            <header><div><h2>Geçmiş deneyler</h2><p>Seçili servis için başlatılan fault deneyleri ve son durumları.</p></div><span>{{ faultExperiments.length }} kayıt</span></header>
            <p v-if="!faultExperiments.length" class="empty-state">Seçili servis ve zaman aralığında fault deneyi bulunmuyor.</p>
            <div v-for="item in faultExperiments" :key="item.id" class="fault-history-row">
              <span><strong>{{ faultTypeLabel(item.fault_type) }}</strong><small>{{ item.service }} · {{ item.duration_seconds }} sn · {{ new Date(item.created_at).toLocaleString('tr-TR') }}</small><small>{{ statusLabel(item.status) }}<template v-if="faultCountdownLabel(item)"> · {{ faultCountdownLabel(item) }}</template></small></span>
              <div class="row-actions"><button v-if="['pending','active'].includes(item.status)" @click="stopFault(item.id)">Durdur</button><button v-if="['completed','stopped','failed'].includes(item.status)" @click="repeatFault(item.id)">Tekrarla</button></div>
            </div>
          </article>
        </section>

        <template v-if="activeView === 'service'">
        <section class="scope-bar" aria-label="Gösterge paneli kapsamı">
          <label>Servis<SelectField :model-value="selectedService" :options="serviceOptions" :disabled="!serviceOptions.length" placeholder="Servis seçin" @update:model-value="selectService" /></label>
          <label>Zaman aralığı<SelectField :model-value="range" :options="rangeOptions" @update:model-value="selectRange" /></label>
          <button class="secondary-button" :disabled="loading || !selectedService" @click="loadDashboard">Yenile</button>
        </section>

        <div v-if="loading && response" class="refresh-indicator" role="status">Servis ölçümleri güncelleniyor</div>
        <p v-if="viewState === 'error'" class="notice notice--error" role="alert">Gösterge paneli isteği başarısız: {{ errorCode }}.</p>
        <LoadingSkeleton v-else-if="viewState === 'loading' && !response" variant="service" />
        <p v-else-if="viewState === 'empty-services'" class="notice">Henüz yerel bir servis bulunmuyor. Yerel demo Telemetry verisini üretip tekrar deneyin.</p>
        <template v-else-if="hasData">
          <p v-if="viewState === 'partial'" class="notice notice--warning" role="status">Kısmi veri: {{ partialGroups.join(", ") }} metrikleri bu kapsam için kullanılamıyor.</p>
          <section class="summary-grid" aria-label="Seçili servis özeti">
            <article class="metric-card"><p>Son ölçümdeki istekler</p><strong>{{ latestSampleCount("http.server.request_count") }}</strong><span>en güncel bir dakikalık dönemde tamamlanan HTTP istekleri</span></article>
            <article class="metric-card"><p>Hata oranı</p><strong>{{ latest("http.server.error_rate", "last") }}%</strong><span>HTTP isteklerinin başarısızlık oranı</span></article>
            <article class="metric-card"><p>p95 gecikme</p><strong>{{ latest("http.server.duration", "p95") }} ms</strong><span>isteklerin %95’i bu süreden hızlı</span></article>
            <article class="metric-card"><p>Queue derinliği</p><strong>{{ latestWhole("queue.depth") }}</strong><span>worker tarafından bekleyen gerçek iş sayısı</span></article>
          </section>
          <section class="chart-grid" aria-label="Metrik eğilimleri">
            <article class="panel"><header><div><p class="eyebrow">HTTP</p><h2>Trafik ve gecikme</h2></div><span>p50 / p95 / p99</span></header><p class="panel-description">Gecikme, bir isteğin tamamlanması için geçen süredir. Grafikteki kırmızı noktalar Detector tarafından normal dışı bulunan beş dakikalık ölçüm dönemlerini gösterir.</p><TrendChart label="HTTP p95 gecikme" :values="values('http.server.duration', 'p95')" :markers="anomalyMarkerIndexes('http.server.duration')" unit="ms" /><dl><div><dt>p50 · tipik istek</dt><dd>{{ latest("http.server.duration", "p50") }} ms</dd></div><div><dt>p95 · yavaş istekler</dt><dd>{{ latest("http.server.duration", "p95") }} ms</dd></div><div><dt>p99 · en yavaş istekler</dt><dd>{{ latest("http.server.duration", "p99") }} ms</dd></div></dl></article>
            <article class="panel"><header><div><p class="eyebrow">RUNTIME</p><h2>CPU ve bellek</h2></div><span>süreç kullanımı</span></header><p class="panel-description">İşlemci ve bellek değerleri istek işlenirken servis sürecinden ölçülür.</p><TrendChart label="Runtime CPU kullanımı" :values="values('runtime.cpu.usage')" unit="yüzde" /><dl><div><dt>CPU</dt><dd>{{ latest("runtime.cpu.usage") }}%</dd></div><div><dt>Bellek</dt><dd>{{ latest("runtime.memory.usage") }} MB</dd></div></dl></article>
            <article class="panel"><header><div><p class="eyebrow">DATABASE</p><h2>Bağlantılar ve sorgular</h2></div><span>yerel PostgreSQL</span></header><p class="panel-description">Sorgu gecikmesi, PostgreSQL işlemlerinin tamamlanma süresini gösterir. Bağlantı değeri ise servisin açık Database bağlantısı sayısını belirtir.</p><TrendChart label="Database sorgu gecikmesi" :values="values('db.query.duration', 'p95')" unit="ms" /><dl><div><dt>Açık bağlantı</dt><dd>{{ latest("db.connection.usage", "last") }}</dd></div><div><dt>Sorgu p95</dt><dd>{{ latest("db.query.duration", "p95") }} ms</dd></div></dl></article>
            <article class="panel"><header><div><p class="eyebrow">QUEUE</p><h2>Arka plan işleri</h2></div><span>{{ queueSourceLabel }}</span></header><p class="panel-description">{{ queueStateDescription }}</p><TrendChart label="Queue derinliği" :values="values('queue.depth', 'last')" unit="mesaj" /><dl class="queue-metrics"><div><dt>Bekleyen iş</dt><dd>{{ queueDepth ?? "—" }}</dd></div><div><dt>Eklenen iş</dt><dd>{{ queuedWorkCount }}</dd></div><div><dt>Tamamlanan iş</dt><dd>{{ completedWorkCount }}</dd></div><div><dt>Hatalı iş</dt><dd>{{ failedWorkCount }}</dd></div></dl><p class="panel-footnote">{{ queueAgeDescription }}</p></article>
          </section>
        </template>
        <p v-else class="notice">Seçili zaman aralığında gösterilecek servis ölçümü bulunamadı.</p>
        </template>
      </div>
      </main>
    </section>
  </div>
</template>
