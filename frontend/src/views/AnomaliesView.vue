<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import LoadingSkeleton from "../components/LoadingSkeleton.vue";
import SelectField from "../components/SelectField.vue";
import { analysisErrorMessage } from "../analysis/labels";
import { getAnomalies, getAnomaly } from "../analysis/service";
import { detectorLabel, evidenceLabel, evidenceValue, reasonLabel, severityLabel } from "../analysis/state";
import type { Anomaly } from "../analysis/types";
import { createLatestGate, errorCode } from "../stores/request-state";
import { rangeOptions, rangeWindow, useScopeStore, type TimeRange } from "../stores/scope";
import { useSessionStore } from "../stores/session";

const route = useRoute();
const session = useSessionStore();
const scope = useScopeStore();
const anomalies = ref<Anomaly[]>([]);
const selectedAnomaly = ref<Anomaly | null>(null);
const analysisLoading = ref(false);
const analysisLoaded = ref(false);
const analysisError = ref("");
const gate = createLatestGate();
const analysisInitialLoading = computed(() => analysisLoading.value && !analysisLoaded.value);
const anomalySeverityCounts = computed(() => ({
  critical: anomalies.value.filter((item) => item.severity === "critical").length,
  warning: anomalies.value.filter((item) => item.severity === "warning").length,
  normal: anomalies.value.filter((item) => item.severity === "normal").length,
}));
const anomalyScoreDifference = computed(() => {
  if (selectedAnomaly.value?.score === null || selectedAnomaly.value?.score === undefined || selectedAnomaly.value.threshold === null) return null;
  return selectedAnomaly.value.score - selectedAnomaly.value.threshold;
});

async function loadAnomalies() {
  await scope.loadServices();
  if (!scope.selectedService) return;
  const ticket = gate.next();
  analysisLoading.value = true; analysisError.value = "";
  if (selectedAnomaly.value?.id !== route.query.karar) selectedAnomaly.value = null;
  try {
    const result = (await session.withFreshAccess((token) => getAnomalies(token, { environment: "local", service: scope.selectedService, ...rangeWindow(scope.analysisRange), limit: "200" }))).results;
    if (gate.isCurrent(ticket)) anomalies.value = result;
  } catch (error) {
    if (gate.isCurrent(ticket)) { anomalies.value = []; analysisError.value = errorCode(error); }
  } finally {
    if (gate.isCurrent(ticket)) { analysisLoaded.value = true; analysisLoading.value = false; }
  }
}
async function openAnomaly(id: string) {
  analysisLoading.value = true;
  try { selectedAnomaly.value = (await session.withFreshAccess((token) => getAnomaly(token, id))).anomaly; }
  catch (error) { analysisError.value = errorCode(error); }
  finally { analysisLoading.value = false; }
}
function selectService(value: string) { scope.selectedService = value; }
function selectAnalysisRange(value: string) { scope.analysisRange = value as TimeRange; void loadAnomalies(); }
watch(() => scope.selectedService, () => { void loadAnomalies(); });
// The rhythm band links a deviating minute here as ?karar=<decision id>.
onMounted(async () => {
  await loadAnomalies();
  if (typeof route.query.karar === "string") await openAnomaly(route.query.karar);
});
</script>

<template>
  <section class="scope-bar" aria-label="Analiz kapsamı">
    <label>Servis<SelectField :model-value="scope.selectedService" :options="scope.serviceOptions" placeholder="Servis seçin" @update:model-value="selectService" /></label>
    <label>Zaman aralığı<SelectField :model-value="scope.analysisRange" :options="rangeOptions" @update:model-value="selectAnalysisRange" /></label>
    <button class="secondary-button" :disabled="analysisLoading" @click="loadAnomalies">Yenile</button>
  </section>
  <p v-if="analysisError" class="notice notice--error" role="alert">{{ analysisErrorMessage(analysisError) }}.</p>
  <div v-if="analysisLoading && !analysisInitialLoading" class="refresh-indicator" role="status">Veriler güncelleniyor</div>
  <LoadingSkeleton v-if="analysisInitialLoading" variant="analysis" />

<section v-if="!analysisInitialLoading" class="analysis-grid" :aria-busy="analysisLoading">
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
</template>
