<script setup lang="ts">
import { activeEnvironment } from "../workspace-context";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import ConfirmDialog from "../components/dashboard/ConfirmDialog.vue";
import DriftShapes from "../components/dashboard/DriftShapes.vue";
import OwlMark from "../components/shared/OwlMark.vue";
import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import SelectMenu from "../components/shared/SelectMenu.vue";
import { experimentOutcome, experimentSteps } from "../analysis/experiment-flow";
import { DURATION_OPTIONS, FAULT_OPTIONS, SEVERITY_OPTIONS, allowedServices, presetParameters, type FaultSeverity } from "../analysis/fault-presets";
import { analysisErrorMessage, experimentStatusLabel, faultCountdownLabel, faultTypeLabel } from "../analysis/labels";
import { getAnomalies, getEvaluations, getIncidents } from "../analysis/service";
import type { Anomaly, DetectorEvaluation, FaultExperiment, IncidentSummary } from "../analysis/types";
import { useExperimentsStore } from "../stores/experiments";
import { rangeWindow, useScopeStore } from "../stores/scope";
import { useSessionStore } from "../stores/session";
import { useToastStore } from "../stores/toast";
import { rhythmPaths } from "../telemetry/rhythm-path";
import { rhythmBeats } from "../telemetry/series";
import { getSeries } from "../telemetry/service";
import type { RhythmBeat } from "../telemetry/series";

const scope = useScopeStore();
const session = useSessionStore();
const experiments = useExperimentsStore();

const faultType = ref("high_latency");
const severity = ref<FaultSeverity>("medium");
const duration = ref("300");
const confirmStart = ref(false);
const decisions = ref<Anomaly[]>([]);
const incidents = ref<IncidentSummary[]>([]);
const evaluations = ref<DetectorEvaluation[]>([]);
const beats = ref<RhythmBeat[]>([]);
let clockTimer: number | undefined;
let pollTimer: number | undefined;

const serviceChoices = computed(() => allowedServices(faultType.value, scope.services.length ? scope.services : scope.serviceOptions.map((item) => item.value)));
const durationTabs = DURATION_OPTIONS.map((item) => ({ value: String(item.seconds), label: item.label }));
const durationLabel = computed(() => DURATION_OPTIONS.find((item) => String(item.seconds) === duration.value)?.label ?? "");
const blocking = computed(() => experiments.blocking);
const live = computed<FaultExperiment | null>(() => blocking.value ?? experiments.list[0] ?? null);
const running = computed(() => Boolean(live.value && ["pending", "active"].includes(live.value.status)));
const steps = computed(() => (live.value ? experimentSteps(live.value, decisions.value, incidents.value, faultTypeLabel(live.value.fault_type)) : []));
const history = computed(() => experiments.list.filter((item) => item.id !== live.value?.id).slice(0, 8));
const outcomeFor = (id: string) => experimentOutcome(evaluations.value.filter((item) => item.experiment_id === id));
const paths = computed(() => rhythmPaths(beats.value, 800, 140));
const headline = computed(() => {
  const run = live.value;
  if (!run) return "Henüz deney yok";
  if (running.value) return `${run.service} üzerinde ${faultTypeLabel(run.fault_type)} sürüyor`;
  if (run.status === "recovering") return `${run.service} toparlanıyor`;
  return `Son deney: ${run.service} · ${faultTypeLabel(run.fault_type)}`;
});
const owlSays = computed(() => {
  const run = live.value;
  if (!run) return "Bir deney başlattığınızda neyi ne zaman fark ettiğimi burada adım adım göstereceğim.";
  const caught = steps.value[2]?.state === "done";
  if (running.value) return caught ? "Sapmayı yakaladım. Olay açıldıysa ayrıntısı Olaylar sayfasında." : "Ritmi izliyorum. Bir sapma yakaladığımda burada göreceksiniz.";
  return caught ? "Bu deneyde sapmayı yakaladım." : "Bu deneyde sapma bulmadım.";
});

watch(faultType, () => {
  if (!serviceChoices.value.includes(scope.selectedService) && serviceChoices.value[0]) scope.selectedService = serviceChoices.value[0];
});

async function loadLive() {
  const run = live.value;
  if (!run) { decisions.value = []; incidents.value = []; beats.value = []; return; }
  const since = new Date(Date.parse(run.started_at ?? run.created_at) - 10 * 60_000);
  const span = { start: since.toISOString(), end: new Date().toISOString() };
  const [anomalies, listed, series] = await Promise.all([
    session.withFreshAccess((token) => getAnomalies(token, { environment: activeEnvironment(), service: run.service, ...span, limit: "50" })).catch(() => null),
    session.withFreshAccess((token) => getIncidents(token, { environment: activeEnvironment(), service: run.service, ...span })).catch(() => null),
    session.withFreshAccess((token) => getSeries(token, { environment: activeEnvironment(), service: run.service, bucket: "1m", start: new Date(Date.now() - 15 * 60_000).toISOString(), end: span.end })).catch(() => null),
  ]);
  decisions.value = anomalies?.results ?? [];
  incidents.value = listed?.results ?? [];
  beats.value = series ? rhythmBeats(series, run.service) : [];
}

async function loadEvaluations() {
  if (!scope.selectedService) return;
  evaluations.value = (await session.withFreshAccess((token) => getEvaluations(token, { environment: activeEnvironment(), service: scope.selectedService, ...rangeWindow("24h") })).catch(() => null))?.results ?? [];
}

// Until the first list and live flow arrive, both panels show skeletons instead of "Henüz deney yok".
const firstLoading = ref(true);

async function load() {
  await scope.loadServices();
  await experiments.load();
  await Promise.all([loadLive(), loadEvaluations()]);
}

const toasts = useToastStore();

/** Start, stop and repeat report their result once as a toast. Load failures stay on the page. */
async function act(run: () => Promise<void>, done: string) {
  await run();
  if (experiments.error) {
    toasts.error(`${analysisErrorMessage(experiments.error)}.`);
    experiments.error = "";
    return;
  }
  toasts.success(done);
  await loadLive();
}

async function start() {
  confirmStart.value = false;
  const service = scope.selectedService;
  const fault = faultTypeLabel(faultType.value);
  await act(() => experiments.create({ environment: activeEnvironment(), service, fault_type: faultType.value, duration_seconds: Number(duration.value), parameters: presetParameters(faultType.value, severity.value), seed: 42 }),
    `${service} üzerinde ${fault} başladı.`);
}
const stopRun = (id: string) => act(() => experiments.stop(id), "Deney durduruldu. Servis eski haline dönüyor.");
const repeatRun = (id: string) => act(() => experiments.repeat(id), "Deney yeniden başladı.");

watch(() => scope.selectedService, () => { void load(); });
onMounted(() => {
  clockTimer = window.setInterval(() => { experiments.clock = Date.now(); }, 1000);
  pollTimer = window.setInterval(() => {
    if (document.visibilityState !== "visible" || !blocking.value) return;
    void experiments.load().then(loadLive);
  }, 10_000);
  void load().finally(() => { firstLoading.value = false; });
});
onBeforeUnmount(() => { window.clearInterval(clockTimer); window.clearInterval(pollTimer); });
</script>

<template>
  <p v-if="experiments.error" class="dash-notice dash-notice--error" role="alert">{{ analysisErrorMessage(experiments.error) }}.</p>

  <div class="exp-grid">
    <section class="exp-form dash-rise" aria-labelledby="exp-form-title">
      <h2 id="exp-form-title" class="sr-only">Yeni deney</h2>
      <fieldset>
        <legend>Arıza türü</legend>
        <div class="exp-faults">
          <button v-for="option in FAULT_OPTIONS" :key="option.type" type="button" class="exp-fault" :aria-pressed="faultType === option.type" @click="faultType = option.type">
            <strong>{{ faultTypeLabel(option.type) }}</strong><span>{{ option.hint }}</span>
            <svg v-if="faultType === option.type" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="m3.5 8.5 3 3 6-7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </button>
        </div>
      </fieldset>
      <div class="exp-field"><span id="exp-service">Servis</span>
        <SelectMenu v-model="scope.selectedService" :options="serviceChoices.map((service) => ({ value: service, label: service }))" labelledby="exp-service" />
      </div>
      <div class="exp-field"><span id="exp-severity">Şiddet</span><SegmentedTabs v-model="severity" :options="SEVERITY_OPTIONS" label="Şiddet" /></div>
      <div class="exp-field"><span>Süre</span><SegmentedTabs v-model="duration" :options="durationTabs" label="Süre" /></div>
      <p class="dash-note exp-safety">Deneyler yalnızca yerel ortamda çalışır. Süre dolunca servis kendiliğinden eski haline döner.</p>
      <button type="button" class="dash-btn" :disabled="experiments.loading || Boolean(blocking) || !scope.selectedService" @click="confirmStart = true">
        {{ blocking ? (blocking.status === 'recovering' ? 'Servis toparlanıyor' : 'Deney sürüyor') : 'Deneyi başlat' }} <span v-if="!blocking" class="dash-arrow" aria-hidden="true">→</span>
      </button>
      <p v-if="blocking" class="dash-note">{{ faultCountdownLabel(blocking, experiments.clock) }}</p>
    </section>

    <section class="exp-live dash-scene dash-rise" style="--rise-delay: 100ms" aria-label="Deney akışı" aria-live="polite">
      <DriftShapes tone="dark" />
      <LoadingSkeleton v-if="firstLoading" variant="flow" tone="dark" :lines="4" label="Deney akışı yükleniyor" />
      <template v-else>
      <div class="exp-live-head">
        <OwlMark :size="64" :alert="running" />
        <div>
          <p class="exp-headline">{{ headline }}</p>
          <p class="exp-say">{{ owlSays }}</p>
        </div>
      </div>
      <svg v-if="beats.length" class="exp-rhythm" viewBox="0 0 800 140" preserveAspectRatio="none" role="img" :aria-label="`${live?.service} son 15 dakikanın ritmi`">
        <path v-if="paths.missing" class="exp-missing" :d="paths.missing" vector-effect="non-scaling-stroke" />
        <path v-if="paths.normal" class="exp-trace" :d="paths.normal" vector-effect="non-scaling-stroke" />
        <path v-for="item in paths.deviating" :key="item.beat.timestamp" class="exp-hot" :d="item.path" vector-effect="non-scaling-stroke" />
      </svg>
      <p v-if="running && live" class="exp-running">Deney sürüyor · {{ faultCountdownLabel(live, experiments.clock) }}</p>
      <ol v-if="steps.length" class="exp-steps">
        <li v-for="(step, index) in steps" :key="step.title" :class="`is-${step.state}`" :style="{ '--rise-delay': `${index * 60}ms` }">
          <span class="exp-dot" aria-hidden="true"><svg v-if="step.state === 'done'" width="12" height="12" viewBox="0 0 12 12"><path d="m2.5 6.5 2.2 2.2L9.5 3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" /></svg></span>
          <span class="exp-step-text">
            <strong>{{ step.title }}</strong>
            <RouterLink v-if="step.link" :to="step.link">{{ step.note }}</RouterLink><span v-else>{{ step.note }}</span>
          </span>
        </li>
      </ol>
      </template>
    </section>
  </div>

  <section class="exp-history dash-rise" style="--rise-delay: 180ms" aria-labelledby="exp-history-title">
    <h2 id="exp-history-title">Önceki deneyler</h2>
    <LoadingSkeleton v-if="firstLoading" variant="records" :lines="3" label="Önceki deneyler yükleniyor" />
    <p v-else-if="!history.length" class="dash-note">{{ scope.selectedService }} için son 24 saatte başka deney yok.</p>
    <div v-for="item in firstLoading ? [] : history" :key="item.id" class="exp-row">
      <span><strong>{{ item.service }} · {{ faultTypeLabel(item.fault_type) }}</strong><small>{{ new Date(item.created_at).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) }} · {{ experimentStatusLabel(item.status) }}</small></span>
      <span class="exp-outcome" :class="{ 'is-missed': outcomeFor(item.id) === 'Sentinel fark etmedi' }">{{ outcomeFor(item.id) ?? '' }}</span>
      <span class="exp-actions">
        <button v-if="['pending', 'active'].includes(item.status)" type="button" class="dash-btn dash-btn--quiet" @click="stopRun(item.id)">Durdur</button>
        <button v-else-if="['completed', 'stopped', 'failed'].includes(item.status)" type="button" class="dash-btn dash-btn--quiet" :disabled="Boolean(blocking)" @click="repeatRun(item.id)">Tekrarla</button>
      </span>
    </div>
  </section>

  <ConfirmDialog :open="confirmStart" title="Deney başlatılsın mı?" confirm-label="Başlat" @confirm="start" @cancel="confirmStart = false">
    {{ scope.selectedService }} üzerinde {{ faultTypeLabel(faultType) }} {{ durationLabel }} boyunca çalışacak. Süre dolunca servis kendiliğinden eski haline döner.
  </ConfirmDialog>
</template>

<style scoped>
.exp-grid { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr); gap: 24px; align-items: start; }
.exp-form { display: grid; gap: 20px; padding: 24px; border: 1px solid var(--color-line); border-radius: 18px; background: var(--color-card); }
.exp-form fieldset { margin: 0; padding: 0; border: 0; }
.exp-form legend, .exp-field { color: var(--color-muted); font-size: 13px; font-weight: 600; }
.exp-faults { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-top: 10px; }
.exp-fault { position: relative; display: grid; gap: 3px; padding: 12px 34px 12px 14px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); color: var(--color-ink); text-align: left; cursor: pointer; transition: border-color 170ms ease, background-color 170ms ease, transform 190ms ease; }
.exp-fault:hover { border-color: var(--color-line-strong); transform: translateY(-1px); }
.exp-fault[aria-pressed="true"] { border-color: var(--color-primary); background: var(--color-sentinel-surface); }
.exp-fault strong { font-size: 14px; }
.exp-fault span { color: var(--color-muted); font-size: 12px; }
.exp-fault svg { position: absolute; top: 12px; right: 12px; color: var(--color-primary); animation: dash-pop 200ms ease; }
.exp-field { display: grid; gap: 8px; justify-items: start; }
.exp-field .select-menu { max-width: 280px; }
.exp-safety { font-size: 13px; }
.exp-live { display: grid; gap: 18px; padding: 24px; border-radius: 18px; background: var(--color-scene); color: var(--color-band-ink); }
.exp-live-head { display: flex; align-items: center; gap: 16px; }
.exp-headline { margin: 0; font-size: 16px; font-weight: 650; }
.exp-say { margin: 4px 0 0; color: var(--color-band-muted); font-family: var(--font-serif); font-size: 17px; line-height: 1.4; }
.exp-rhythm { width: 100%; height: 110px; }
.exp-trace, .exp-hot, .exp-missing { fill: none; stroke-linejoin: round; stroke-linecap: round; }
.exp-trace { stroke: var(--color-pulse); stroke-width: 2; }
.exp-hot { stroke: var(--color-warn); stroke-width: 2.5; animation: dash-pulse .8s ease-in-out infinite alternate; }
.exp-missing { stroke: var(--color-silent); stroke-dasharray: 5 5; }
.exp-running { margin: 0; color: #f0b27a; font-size: 13px; font-weight: 600; }
.exp-running::before { content: ""; display: inline-block; width: 7px; height: 7px; margin-right: 8px; border-radius: 50%; background: #f0b27a; animation: dash-pulse 1s ease-in-out infinite alternate; }
.exp-steps { display: grid; gap: 0; margin: 0; padding: 0; list-style: none; }
.exp-steps li { position: relative; display: grid; grid-template-columns: 22px minmax(0, 1fr); gap: 12px; padding: 0 0 16px; animation: dash-rise 420ms cubic-bezier(.2, .7, .2, 1) backwards; animation-delay: var(--rise-delay); }
.exp-steps li:not(:last-child)::before { content: ""; position: absolute; left: 10px; top: 22px; bottom: 0; width: 2px; background: var(--color-band-line); }
.exp-dot { display: grid; width: 22px; height: 22px; place-items: center; border: 2px solid var(--color-band-line); border-radius: 50%; color: var(--color-scene); }
.is-done .exp-dot { border-color: #9fd3bd; background: #9fd3bd; }
.is-current .exp-dot { border-color: #f0b27a; box-shadow: 0 0 0 4px rgba(240, 178, 122, .2); animation: dash-pulse .9s ease-in-out infinite alternate; }
.is-missed .exp-dot { border-style: dashed; }
.exp-step-text { display: grid; gap: 2px; font-size: 14px; }
.exp-step-text > span, .exp-step-text a { color: var(--color-band-muted); font-size: 13px; }
.exp-step-text a { color: #cfe2f6; }
.is-waiting .exp-step-text strong, .is-missed .exp-step-text strong { color: var(--color-band-muted); font-weight: 600; }
.exp-history { display: grid; gap: 4px; }
.exp-history h2 { margin: 0 0 8px; color: var(--color-heading); font-size: 17px; font-weight: 650; }
.exp-row { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; gap: 16px; padding: 12px 6px; border-bottom: 1px solid var(--color-line); transition: padding 190ms ease, background-color 170ms ease; }
.exp-row:hover { padding-left: 12px; background: var(--color-surface-alt); }
.exp-row > span:first-child { display: grid; gap: 3px; }
.exp-row small { color: var(--color-muted); }
.exp-outcome { color: var(--color-heading); font-size: 14px; font-weight: 600; }
.exp-outcome.is-missed { color: var(--color-warn-ink); }
.exp-actions .dash-btn { min-height: 36px; padding: 0 14px; }
@media (max-width: 1080px) { .exp-grid { grid-template-columns: 1fr; } }
@media (max-width: 560px) { .exp-faults { grid-template-columns: 1fr; } .exp-row { grid-template-columns: 1fr; } }
</style>
