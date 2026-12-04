<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import LoadingSkeleton from "../components/LoadingSkeleton.vue";
import SelectField from "../components/SelectField.vue";
import { analysisErrorMessage, experimentStatusLabel as statusLabel, faultCountdownLabel as countdown, faultTypeLabel } from "../analysis/labels";
import { normalizedFaultDuration } from "../analysis/state";
import type { FaultExperiment } from "../analysis/types";
import { useExperimentsStore } from "../stores/experiments";
import { rangeOptions, useScopeStore, type TimeRange } from "../stores/scope";

const scope = useScopeStore();
const experiments = useExperimentsStore();
const analysisLoading = computed(() => experiments.loading);
const analysisInitialLoading = computed(() => experiments.loading && !experiments.loaded);
const blockingFault = computed(() => experiments.blocking);
const faultExperiments = computed(() => experiments.list);
const localError = ref("");
const analysisError = computed(() => localError.value || experiments.error);
let clockTimer: number | undefined;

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

function faultCountdownLabel(experiment: FaultExperiment) {
  return countdown(experiment, experiments.clock);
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
    localError.value = "fault_duration_invalid";
    return;
  }
  localError.value = "";
  await experiments.create({ environment: "local", service: scope.selectedService, fault_type: faultType.value, duration_seconds: duration, parameters: faultParameters(), seed: 42 });
}
function stopFault(id: string) { localError.value = ""; void experiments.stop(id); }
function repeatFault(id: string) { localError.value = ""; void experiments.repeat(id); }
async function load() { await scope.loadServices(); await experiments.load(); }
function selectService(value: string) { scope.selectedService = value; }
function selectAnalysisRange(value: string) { scope.analysisRange = value as TimeRange; void load(); }
watch(() => scope.selectedService, () => { void load(); });
onMounted(() => {
  clockTimer = window.setInterval(() => { experiments.clock = Date.now(); }, 1000);
  void load();
});
onBeforeUnmount(() => { if (clockTimer !== undefined) window.clearInterval(clockTimer); });
</script>

<template>
  <section class="scope-bar" aria-label="Analiz kapsamı">
    <label>Servis<SelectField :model-value="scope.selectedService" :options="scope.serviceOptions" placeholder="Servis seçin" @update:model-value="selectService" /></label>
    <label>Zaman aralığı<SelectField :model-value="scope.analysisRange" :options="rangeOptions" @update:model-value="selectAnalysisRange" /></label>
    <button class="secondary-button" :disabled="analysisLoading" @click="load">Yenile</button>
  </section>
  <p v-if="analysisError" class="notice notice--error" role="alert">{{ analysisErrorMessage(analysisError) }}.</p>
  <div v-if="analysisLoading && !analysisInitialLoading" class="refresh-indicator" role="status">Veriler güncelleniyor</div>
  <LoadingSkeleton v-if="analysisInitialLoading" variant="analysis" />

<section v-if="!analysisInitialLoading" class="fault-workspace" :aria-busy="analysisLoading">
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
</template>
