<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import TrendChart from "../components/TrendChart.vue";
import SelectField from "../components/SelectField.vue";
import LoadingSkeleton from "../components/LoadingSkeleton.vue";
import { getAnomalies } from "../analysis/service";
import type { Anomaly } from "../analysis/types";
import { createLatestGate, errorCode as toErrorCode } from "../stores/request-state";
import { rangeOptions, rangeWindow, useScopeStore, type TimeRange } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { dashboardState } from "../telemetry/dashboard-state";
import { getAggregates } from "../telemetry/service";
import type { MetricGroup, TelemetryAggregateResponse, TelemetryPoint } from "../telemetry/types";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const scope = useScopeStore();
const response = ref<TelemetryAggregateResponse | null>(null);
const anomalies = ref<Anomaly[]>([]);
const loading = ref(false);
const errorCode = ref("");
const gate = createLatestGate();

const serviceName = computed(() => (typeof route.params.name === "string" ? route.params.name : ""));
const hasData = computed(() => Boolean(response.value?.points.length));
const partialGroups = computed(() => {
  if (!response.value) return [] as MetricGroup[];
  return (Object.keys(response.value.availability) as MetricGroup[]).filter((key) => !response.value?.availability[key]);
});
const viewState = computed(() => dashboardState({
  loading: loading.value,
  errorCode: errorCode.value,
  services: scope.loaded ? scope.services : [serviceName.value],
  response: response.value,
}));

async function loadDashboard() {
  const service = serviceName.value;
  if (!service) return;
  const ticket = gate.next();
  const period = rangeWindow(scope.serviceRange);
  loading.value = true;
  errorCode.value = "";
  try {
    const aggregates = await session.withFreshAccess((token) => getAggregates(token, { environment: "local", service, ...period }));
    const decisions = (await session.withFreshAccess((token) => getAnomalies(token, { environment: "local", service, ...period, limit: "200" }))).results;
    if (!gate.isCurrent(ticket)) return;
    response.value = aggregates;
    anomalies.value = decisions;
  } catch (error) {
    if (!gate.isCurrent(ticket)) return;
    response.value = null;
    errorCode.value = toErrorCode(error);
  } finally {
    if (gate.isCurrent(ticket)) loading.value = false;
  }
}

// /servisler without a name opens the selected (or first discovered) service.
watch(serviceName, async (name) => {
  if (!name) {
    await scope.loadServices();
    if (scope.selectedService) void router.replace({ name: "service", params: { name: scope.selectedService } });
    return;
  }
  scope.selectedService = name;
  response.value = null;
  void loadDashboard();
}, { immediate: true });

function selectService(value: string) {
  void router.push({ name: "service", params: { name: value } });
}

function selectRange(value: string) {
  scope.serviceRange = value as TimeRange;
  void loadDashboard();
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

const queueSourceLabel = computed(() => serviceName.value ? `${serviceName.value} Queue` : "Servis Queue verisi");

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
</script>

<template>
  <section class="scope-bar" aria-label="Gösterge paneli kapsamı">
    <label>Servis<SelectField :model-value="serviceName" :options="scope.serviceOptions" :disabled="!scope.serviceOptions.length" placeholder="Servis seçin" @update:model-value="selectService" /></label>
    <label>Zaman aralığı<SelectField :model-value="scope.serviceRange" :options="rangeOptions" @update:model-value="selectRange" /></label>
    <button class="secondary-button" :disabled="loading || !serviceName" @click="loadDashboard">Yenile</button>
  </section>

  <div v-if="loading && response" class="refresh-indicator" role="status">Servis ölçümleri güncelleniyor</div>
  <p v-if="errorCode === 'telemetry_service_not_found'" class="notice notice--warning" role="alert">“{{ serviceName }}” adında izlenen bir servis bulunamadı. Listeden bir servis seçin.</p>
  <p v-else-if="viewState === 'error'" class="notice notice--error" role="alert">Gösterge paneli isteği başarısız: {{ errorCode }}.</p>
  <LoadingSkeleton v-else-if="(viewState === 'loading' || !serviceName) && !response" variant="service" />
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
