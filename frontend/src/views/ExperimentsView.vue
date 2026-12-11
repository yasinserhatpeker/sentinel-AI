<script setup lang="ts">
import { defineCopy, intlLocale } from "../i18n";

const copy = defineCopy({
  tr: {
    none: "Henüz deney yok",
    runningTitle: (service: string, fault: string) => `${service} üzerinde ${fault} sürüyor`,
    recoveringTitle: (service: string) => `${service} toparlanıyor`,
    lastTitle: (service: string, fault: string) => `Son deney: ${service} · ${fault}`,
    intro: "Bir deney başlattığınızda neyi ne zaman fark ettiğimi burada adım adım göstereceğim.",
    caughtLive: "Sapmayı yakaladım. Olay açıldıysa ayrıntısı Olaylar sayfasında.",
    watching: "Ritmi izliyorum. Bir sapma yakaladığımda burada göreceksiniz.",
    caught: "Bu deneyde sapmayı yakaladım.", missed: "Bu deneyde sapma bulmadım.",
    started: (service: string, fault: string) => `${service} üzerinde ${fault} başladı.`,
    stopped: "Deney durduruldu. Servis eski haline dönüyor.", repeated: "Deney yeniden başladı.",
    newTitle: "Yeni deney", faultType: "Arıza türü", service: "Servis", severity: "Şiddet", duration: "Süre",
    safety: "Deneyler yalnızca demo ortamında çalışır. Süre dolunca servis kendiliğinden eski haline döner.",
    recovering: "Servis toparlanıyor", running: "Deney sürüyor", start: "Deneyi başlat",
    flow: "Deney akışı", flowLoading: "Deney akışı yükleniyor",
    rhythm: (service: string) => `${service} son 15 dakikanın ritmi`,
    history: "Önceki deneyler", historyLoading: "Önceki deneyler yükleniyor",
    noHistory: (service: string) => `${service} için son 24 saatte başka deney yok.`,
    stop: "Durdur", repeat: "Tekrarla",
    confirmTitle: "Deney başlatılsın mı?", confirmStart: "Başlat",
    confirmBody: (service: string, fault: string, duration: string) => `${service} üzerinde ${fault} ${duration} boyunca çalışacak. Süre dolunca servis kendiliğinden eski haline döner.`,
  },
  en: {
    none: "No experiments yet",
    runningTitle: (service: string, fault: string) => `${fault} running on ${service}`,
    recoveringTitle: (service: string) => `${service} is recovering`,
    lastTitle: (service: string, fault: string) => `Last experiment: ${service} · ${fault}`,
    intro: "When you start an experiment, I'll show you here, step by step, what I noticed and when.",
    caughtLive: "I caught the deviation. If an incident was opened, the details are on the Incidents page.",
    watching: "I'm watching the rhythm. You'll see it here when I catch a deviation.",
    caught: "I caught the deviation in this experiment.", missed: "I didn't find a deviation in this experiment.",
    started: (service: string, fault: string) => `${fault} started on ${service}.`,
    stopped: "Experiment stopped. The service is going back to normal.", repeated: "Experiment started again.",
    newTitle: "New experiment", faultType: "Fault type", service: "Service", severity: "Severity", duration: "Duration",
    safety: "Experiments run only in the demo environment. The service goes back to normal on its own when time is up.",
    recovering: "Service recovering", running: "Experiment running", start: "Start experiment",
    flow: "Experiment flow", flowLoading: "Loading experiment flow",
    rhythm: (service: string) => `${service} rhythm over the last 15 minutes`,
    history: "Previous experiments", historyLoading: "Loading previous experiments",
    noHistory: (service: string) => `No other experiments on ${service} in the last 24 hours.`,
    stop: "Stop", repeat: "Repeat",
    confirmTitle: "Start this experiment", confirmStart: "Start",
    confirmBody: (service: string, fault: string, duration: string) => `${fault} will run on ${service} for ${duration}. The service goes back to normal on its own when time is up.`,
  },
});
import { activeEnvironment } from "../api/workspace-context";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import ConfirmDialog from "../components/dashboard/ConfirmDialog.vue";
import OwlMark from "../components/shared/OwlMark.vue";
import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import SelectMenu from "../components/shared/SelectMenu.vue";
import { experimentOutcome, experimentSteps } from "../experiments/experiment-flow";
import { DURATION_OPTIONS, SEVERITY_OPTIONS, allowedServices, availableFaults, presetParameters, type FaultSeverity, type FaultTarget } from "../experiments/fault-presets";
import { analysisErrorMessage } from "../incidents/labels";
import { experimentStatusLabel, faultCountdownLabel, faultTypeLabel } from "../experiments/labels";
import { getAnomalies, getIncidents } from "../incidents/service";
import { getEvaluations, getFaultTargets } from "../experiments/service";
import type { Anomaly, IncidentSummary } from "../incidents/types";
import type { DetectorEvaluation, FaultExperiment } from "../experiments/types";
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

// The demo system declares which of its services accept which faults; nothing is listed here.
const targets = ref<FaultTarget[]>([]);
const faultChoices = computed(() => availableFaults(targets.value));
const serviceChoices = computed(() => allowedServices(faultType.value, targets.value));
const durationTabs = DURATION_OPTIONS.map((item) => ({ value: String(item.seconds), get label() { return item.label; } }));
const durationLabel = computed(() => DURATION_OPTIONS.find((item) => String(item.seconds) === duration.value)?.label ?? "");
const blocking = computed(() => experiments.blocking);
const live = computed<FaultExperiment | null>(() => blocking.value ?? experiments.list[0] ?? null);
const running = computed(() => Boolean(live.value && ["pending", "active"].includes(live.value.status)));
const steps = computed(() => (live.value ? experimentSteps(live.value, decisions.value, incidents.value, faultTypeLabel(live.value.fault_type)) : []));
const history = computed(() => experiments.list.filter((item) => item.id !== live.value?.id).slice(0, 8));
const outcomeFor = (id: string) => experimentOutcome(evaluations.value.filter((item) => item.experiment_id === id));
const missedFor = (id: string) => {
  const own = evaluations.value.filter((item) => item.experiment_id === id);
  return own.length > 0 && own.every((item) => item.detection_delay_seconds === null);
};
const paths = computed(() => rhythmPaths(beats.value, 800, 140));
const headline = computed(() => {
  const run = live.value;
  if (!run) return copy().none;
  if (running.value) return copy().runningTitle(run.service, faultTypeLabel(run.fault_type));
  if (run.status === "recovering") return copy().recoveringTitle(run.service);
  return copy().lastTitle(run.service, faultTypeLabel(run.fault_type));
});
const owlSays = computed(() => {
  const run = live.value;
  if (!run) return copy().intro;
  const caught = steps.value[2]?.state === "done";
  if (running.value) return caught ? copy().caughtLive : copy().watching;
  return caught ? copy().caught : copy().missed;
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

async function loadTargets() {
  targets.value = (await session.withFreshAccess((token) => getFaultTargets(token)).catch(() => null))?.targets ?? [];
  if (faultChoices.value.length && !faultChoices.value.some((option) => option.type === faultType.value)) faultType.value = faultChoices.value[0]!.type;
  if (!serviceChoices.value.includes(scope.selectedService) && serviceChoices.value[0]) scope.selectedService = serviceChoices.value[0];
}

async function load() {
  await Promise.all([scope.loadServices(), loadTargets()]);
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
    copy().started(service, fault));
}
const stopRun = (id: string) => act(() => experiments.stop(id), copy().stopped);
const repeatRun = (id: string) => act(() => experiments.repeat(id), copy().repeated);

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
      <h2 id="exp-form-title" class="sr-only">{{ copy().newTitle }}</h2>
      <fieldset>
        <legend>{{ copy().faultType }}</legend>
        <div class="exp-faults">
          <button v-for="option in faultChoices" :key="option.type" type="button" class="exp-fault" :aria-pressed="faultType === option.type" @click="faultType = option.type">
            <strong>{{ faultTypeLabel(option.type) }}</strong><span>{{ option.hint }}</span>
            <svg v-if="faultType === option.type" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="m3.5 8.5 3 3 6-7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </button>
        </div>
      </fieldset>
      <div class="exp-field"><span id="exp-service">{{ copy().service }}</span>
        <SelectMenu v-model="scope.selectedService" :options="serviceChoices.map((service) => ({ value: service, label: service }))" labelledby="exp-service" />
      </div>
      <div class="exp-field"><span id="exp-severity">{{ copy().severity }}</span><SegmentedTabs v-model="severity" :options="SEVERITY_OPTIONS" :label="copy().severity" /></div>
      <div class="exp-field"><span>{{ copy().duration }}</span><SegmentedTabs v-model="duration" :options="durationTabs" :label="copy().duration" /></div>
      <p class="dash-note exp-safety">{{ copy().safety }}</p>
      <button type="button" class="dash-btn" :disabled="experiments.loading || Boolean(blocking) || !scope.selectedService" @click="confirmStart = true">
        {{ blocking ? (blocking.status === 'recovering' ? copy().recovering : copy().running) : copy().start }} <span v-if="!blocking" class="dash-arrow" aria-hidden="true">→</span>
      </button>
      <p v-if="blocking" class="dash-note">{{ faultCountdownLabel(blocking, experiments.clock) }}</p>
    </section>

    <section class="exp-live dash-scene dash-rise" style="--rise-delay: 100ms" :aria-label="copy().flow" aria-live="polite">
      <LoadingSkeleton v-if="firstLoading" variant="flow" tone="dark" :lines="4" :label="copy().flowLoading" />
      <template v-else>
      <div class="exp-live-head">
        <OwlMark :size="64" :alert="running" />
        <div>
          <p class="exp-headline">{{ headline }}</p>
          <p class="exp-say">{{ owlSays }}</p>
        </div>
      </div>
      <svg v-if="beats.length" class="exp-rhythm" viewBox="0 0 800 140" preserveAspectRatio="none" role="img" :aria-label="copy().rhythm(live?.service ?? '')">
        <path v-if="paths.missing" class="exp-missing" :d="paths.missing" vector-effect="non-scaling-stroke" />
        <path v-if="paths.normal" class="exp-trace" :d="paths.normal" vector-effect="non-scaling-stroke" />
        <path v-for="item in paths.deviating" :key="item.beat.timestamp" class="exp-hot" :d="item.path" vector-effect="non-scaling-stroke" />
      </svg>
      <p v-if="running && live" class="exp-running">{{ copy().running }} · {{ faultCountdownLabel(live, experiments.clock) }}</p>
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
    <h2 id="exp-history-title">{{ copy().history }}</h2>
    <LoadingSkeleton v-if="firstLoading" variant="records" :lines="3" :label="copy().historyLoading" />
    <p v-else-if="!history.length" class="dash-note">{{ copy().noHistory(scope.selectedService) }}</p>
    <div v-for="item in firstLoading ? [] : history" :key="item.id" class="exp-row">
      <span><strong>{{ item.service }} · {{ faultTypeLabel(item.fault_type) }}</strong><small>{{ new Date(item.created_at).toLocaleString(intlLocale(), { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) }} · {{ experimentStatusLabel(item.status) }}</small></span>
      <span class="exp-outcome" :class="{ 'is-missed': missedFor(item.id) }">{{ outcomeFor(item.id) ?? '' }}</span>
      <span class="exp-actions">
        <button v-if="['pending', 'active'].includes(item.status)" type="button" class="dash-btn dash-btn--quiet" @click="stopRun(item.id)">{{ copy().stop }}</button>
        <button v-else-if="['completed', 'stopped', 'failed'].includes(item.status)" type="button" class="dash-btn dash-btn--quiet" :disabled="Boolean(blocking)" @click="repeatRun(item.id)">{{ copy().repeat }}</button>
      </span>
    </div>
  </section>

  <ConfirmDialog :open="confirmStart" :title="copy().confirmTitle" :confirm-label="copy().confirmStart" @confirm="start" @cancel="confirmStart = false">
    {{ copy().confirmBody(scope.selectedService, faultTypeLabel(faultType), durationLabel) }}
  </ConfirmDialog>
</template>

<style scoped>
.exp-grid { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr); gap: 24px; align-items: start; }
.exp-form { display: grid; gap: 20px; padding: 24px; border: 1px solid var(--color-line); border-radius: 18px; background: var(--color-card); }
.exp-form fieldset { margin: 0; padding: 0; border: 0; }
.exp-form legend, .exp-field { color: var(--color-muted); font-size: 13px; font-weight: 600; }
.exp-faults { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-top: 10px; }
.exp-fault { position: relative; display: grid; gap: 3px; padding: 12px 34px 12px 14px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); color: var(--color-ink); text-align: left; cursor: pointer; transition: border-color 170ms ease, background-color 170ms ease, transform 190ms ease; }
@media (hover: hover) { .exp-fault:hover { border-color: var(--color-line-strong); } }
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
@media (hover: hover) { .exp-row:hover { padding-left: 12px; background: var(--color-surface-alt); } }
.exp-row > span:first-child { display: grid; gap: 3px; }
.exp-row small { color: var(--color-muted); }
.exp-outcome { color: var(--color-heading); font-size: 14px; font-weight: 600; }
.exp-outcome.is-missed { color: var(--color-warn-ink); }
.exp-actions .dash-btn { min-height: 36px; padding: 0 14px; }
@media (max-width: 1080px) { .exp-grid { grid-template-columns: 1fr; } }
@media (max-width: 560px) { .exp-faults { grid-template-columns: 1fr; } .exp-row { grid-template-columns: 1fr; } }
</style>
