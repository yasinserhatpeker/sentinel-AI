<script setup lang="ts">
import { atClock } from "../../telemetry/clock-suffix";
import { computed, ref, toRef, watch } from "vue";

import { incidentStory } from "../../analysis/incident-story";
import { isProviderRetrying } from "../../analysis/retry";
import { detectedAt, detectorsAgree, deviationLevel, evidenceRows, filterIncidents, INCIDENT_TABS, splitByAge, STATUS_LABEL, type IncidentTab } from "../../analysis/sentinel-finding";
import type { IncidentDetail, IncidentSummary, TraceDetailResponse } from "../../analysis/types";
import { useEvidenceBaselines } from "../../analysis/use-baselines";
import { serviceRole } from "../../telemetry/service-view";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import DriftShapes from "./DriftShapes.vue";
import EvidenceTable from "./EvidenceTable.vue";
import IncidentMetricPanel from "./IncidentMetricPanel.vue";
import IncidentRow from "./IncidentRow.vue";
import OwlMark from "../shared/OwlMark.vue";
import SegmentedTabs from "./SegmentedTabs.vue";
import SpreadDiagram from "./SpreadDiagram.vue";
import StepReveal from "./StepReveal.vue";
import { useOverviewStore } from "../../stores/overview";

const props = defineProps<{ incidents: IncidentSummary[]; selected: IncidentDetail | null; busy: boolean; detailLoading?: boolean; statusHeld: boolean; analysisWaitLong: boolean; traceDetail: TraceDetailResponse | null; traceLoading: boolean; traceError: string }>();
const emit = defineEmits<{
  inspect: [id: string];
  changeStatus: [status: "investigating" | "resolved"];
  analyze: [];
  refreshDetail: [];
  inspectTrace: [traceId: string, observedAt: string];
}>();

const overview = useOverviewStore();
const dependencies = computed(() => overview.data?.dependencies ?? []);
const tab = ref<IncidentTab>("open");
const tabs = computed(() => INCIDENT_TABS.map((item) => ({ ...item, count: filterIncidents(props.incidents, item.value).length })));
const visible = computed(() => filterIncidents(props.incidents, tab.value));
const groups = computed(() => splitByAge(visible.value));
const olderOpen = ref(false);
watch(() => [props.selected?.id, groups.value.older.length] as const, ([id]) => {
  if (id && groups.value.older.some((item) => item.id === id)) olderOpen.value = true;
}, { immediate: true });

const selectedRef = toRef(props, "selected");
const baselines = useEvidenceBaselines(selectedRef);
const story = computed(() => (props.selected ? incidentStory(props.selected).join(" ") : ""));
const level = computed(() => deviationLevel(props.selected?.anomalies.map((item) => item.severity) ?? []));
const agree = computed(() => (props.selected ? detectorsAgree(props.selected.anomalies) : false));
const rows = computed(() => (props.selected ? evidenceRows(props.selected, baselines.value) : []));
const analysis = computed(() => props.selected?.analysis ?? null);
const result = computed(() => (analysis.value?.status === "complete" ? analysis.value.result : null));

const confirmResolve = ref(false);
watch(() => props.selected?.id, () => { confirmResolve.value = false; });
function resolveConfirmed() {
  confirmResolve.value = false;
  emit("changeStatus", "resolved");
}

const clock = (value: string) => new Date(value).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
const when = (value: string) => {
  const date = new Date(value);
  const today = new Date();
  return date.toDateString() === today.toDateString() ? `bugün ${clock(value)}` : date.toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
};
const timeline = computed(() => {
  const incident = props.selected;
  if (!incident) return "";
  const end = incident.resolved_at ?? (incident.status === "resolved" ? incident.last_seen_at : new Date().toISOString());
  const minutes = Math.max(1, Math.round((Date.parse(end) - Date.parse(incident.started_at)) / 60_000));
  const span = minutes >= 120 ? `${Math.round(minutes / 60)} saat` : `${minutes} dakika`;
  return incident.status === "resolved" ? `${atClock(clock(incident.started_at))} başladı · ${span} sürdü` : `${atClock(clock(incident.started_at))} başladı · ${minutes >= 120 ? `${Math.round(minutes / 60)} saattir` : `${minutes} dakikadır`} sürüyor`;
});
const title = computed(() => {
  const incident = props.selected;
  if (!incident) return "";
  return incident.status === "resolved" ? `${incident.root_service} servisindeki sapma kapandı` : `${incident.root_service} servisinde sapma`;
});
const finding = computed(() => result.value?.probable_root_cause ?? `${props.selected?.root_service} servisinin ölçümleri olağan davranışından ayrıldı.`);
const eventName: Record<string, string> = { opened: "Olay açıldı", anomaly_linked: "Ölçüm olaya bağlandı", status_changed: "Durum değişti", auto_resolved: "Servis normale döndü, olay kapandı" };
// Rule-driven steps are recorded with the system actor; the operator sees them as Sentinel.
const actorName = (actor: string) => (actor === "system" ? "Sentinel" : actor);
const availabilityName: Record<string, string> = { metrics: "Ölçümler", logs: "Günlük kayıtları", traces: "İstek izleri", deployments: "Sürüm değişiklikleri" };
</script>

<template>
  <section class="incidents" :aria-busy="busy">
    <section class="incident-list" aria-label="Olay listesi">
      <SegmentedTabs v-model="tab" :options="tabs" label="Olay durumu" />
      <p v-if="!visible.length" class="dash-note incident-empty">{{ incidents.length ? "Bu sekmede olay yok." : "Son 24 saatte olay yok. Sentinel bir sapma yakalarsa burada görürsünüz." }}</p>
      <p v-if="visible.length && !groups.recent.length" class="dash-note incident-empty">Son 24 saatte bu sekmede olay yok.</p>
      <IncidentRow v-for="(incident, index) in groups.recent" :key="incident.id" :incident="incident" :selected="selected?.id === incident.id" :when="when(incident.started_at)" :delay="Math.min(index, 8) * 40" @inspect="emit('inspect', $event)" />
      <details v-if="groups.older.length" class="incident-older" :open="olderOpen" @toggle="olderOpen = ($event.target as HTMLDetailsElement).open">
        <summary>Daha eski olaylar ({{ groups.older.length }})</summary>
        <div class="incident-older-list">
          <IncidentRow v-for="incident in groups.older" :key="incident.id" :incident="incident" :selected="selected?.id === incident.id" :when="when(incident.started_at)" :delay="0" @inspect="emit('inspect', $event)" />
        </div>
      </details>
    </section>

    <article class="incident-detail">
      <div v-if="detailLoading" class="incident-detail-skeleton">
        <LoadingSkeleton variant="lines" :lines="3" label="Olay yükleniyor" />
        <LoadingSkeleton variant="chart" label="Olay ölçümleri yükleniyor" />
        <LoadingSkeleton variant="records" :lines="3" label="Olay kanıtları yükleniyor" />
      </div>
      <p v-else-if="!selected" class="dash-note incident-empty">Ayrıntıyı görmek için listeden bir olay seçin.</p>
      <template v-else>
        <header class="incident-head dash-rise">
          <p class="incident-meta"><span :class="`is-${selected.severity}`">{{ selected.severity === 'critical' ? 'Kritik' : 'Uyarı' }}</span> · {{ STATUS_LABEL[selected.status] }} · {{ timeline }}</p>
          <h2>{{ title }}</h2>
          <p class="dash-note">{{ story }}</p>
          <SpreadDiagram v-if="selected.services.length > 1 && dependencies.length" :incident="selected" :dependencies="dependencies" />
        </header>

        <section class="finding dash-scene dash-rise" style="--rise-delay: 80ms" aria-labelledby="finding-title">
          <DriftShapes tone="dark" />
          <div class="finding-top">
            <OwlMark :alert="selected.status !== 'resolved'" :size="72" />
            <div class="finding-main">
              <h3 id="finding-title" class="sr-only">Sentinel’in bulgusu</h3>
              <p class="finding-say">{{ finding }}</p>
              <dl class="finding-facts">
                <div><dt>Tespit</dt><dd>{{ detectedAt(selected) }}</dd></div>
                <div>
                  <dt>Sapma düzeyi</dt>
                  <dd class="finding-level"><span class="finding-meter" :aria-label="`${level.step} / 3`"><i v-for="step in 3" :key="step" :class="{ on: step <= level.step }" /></span>{{ level.label }}</dd>
                </div>
              </dl>
              <p class="finding-how">Sentinel bu dakikayı servisin alışılmış davranışıyla karşılaştırdı ve belirgin biçimde farklı buldu.<template v-if="agree"> Sentinel iki ayrı yoldan baktı, ikisi de aynı dakikayı gösterdi.</template></p>
            </div>
          </div>

          <div class="finding-suggestion" aria-live="polite">
            <div class="finding-suggestion-head"><h3>Ne yapılabilir</h3></div>
            <template v-if="result">
              <StepReveal v-if="result.next_steps.length" :steps="result.next_steps" :reveal-key="analysis!.id" />
              <p v-else class="finding-muted">Önce ilgili servis ölçümlerini ve kayıtları inceleyin.</p>
              <p class="finding-muted">{{ result.evidence_ids.length }} kanıta dayanıyor</p>
              <details v-if="result.alternative_hypotheses.length" class="finding-more"><summary>Başka olası nedenler</summary><ul><li v-for="item in result.alternative_hypotheses" :key="item">{{ item }}</li></ul></details>
            </template>
            <template v-else-if="analysis?.status === 'pending'">
              <p class="finding-thinking" role="status">{{ analysisWaitLong ? 'Bu biraz uzun sürdü. Birazdan yeniden bakın.' : isProviderRetrying(analysis) ? 'Sentinel birazdan yeniden deneyecek.' : 'Sentinel olaya bakıyor…' }}</p>
              <LoadingSkeleton variant="lines" :lines="3" label="Sentinel inceliyor" />
            </template>
            <p v-else-if="analysis?.status === 'failed'" class="finding-muted" role="status">Şu an hazırlanamadı. {{ analysis.failure_code === 'analysis_provider_not_configured' ? 'Bu özellik henüz açık değil.' : 'Biraz sonra yeniden deneyin.' }}</p>
            <p v-else class="finding-muted">Sentinel bu olay için neye bakmanız gerektiğini çıkarabilir.</p>
            <div class="finding-actions">
              <button v-if="analysis?.status === 'pending'" type="button" class="dash-btn dash-btn--ghost" :disabled="busy" @click="emit('refreshDetail')">Durumu yenile</button>
              <button v-else type="button" class="dash-btn dash-btn--ghost" :disabled="busy || !selected.context.evidence_ids.length" @click="emit('analyze')">{{ result ? 'Yeniden incele' : analysis?.status === 'failed' ? 'Tekrar dene' : 'Sentinel incelesin' }}</button>
            </div>
          </div>
        </section>

        <IncidentMetricPanel class="dash-rise" style="--rise-delay: 160ms" :incident="selected" />

        <section class="incident-block dash-rise" style="--rise-delay: 220ms" aria-labelledby="evidence-title">
          <h3 id="evidence-title">Kanıtlar</h3>
          <table v-if="rows.length" class="evidence-plain">
            <thead><tr><th scope="col">Ölçüm</th><th scope="col">Şimdi</th><th scope="col">Normalde</th><th scope="col">Değişim</th></tr></thead>
            <tbody><tr v-for="row in rows" :key="row.key"><th scope="row">{{ row.label }}</th><td>{{ row.now }}</td><td>{{ row.normal }}</td><td :class="{ 'is-up': row.rising }">{{ row.change }}</td></tr></tbody>
          </table>
          <p v-else class="dash-note">Bu olay için saklanan ölçüm yok.</p>
          <details class="incident-record">
            <summary>Karar kaydı</summary>
            <p class="dash-note">Bu karar, olayın başladığı dakikanın ölçümleri, model sürümü ve ayarlarla birlikte kaydedildi.</p>
            <EvidenceTable v-if="selected.context.decisions.length" :decisions="selected.context.decisions" />
            <h4>Zaman çizelgesi</h4>
            <ol class="incident-timeline"><li v-for="(event, index) in selected.timeline" :key="index"><strong>{{ eventName[event.event_type] ?? event.event_type }}</strong> · {{ when(event.occurred_at) }}<template v-if="event.actor"> · {{ actorName(event.actor) }}</template></li></ol>
            <h4>İlgili kayıtlar</h4>
            <p class="incident-availability"><span v-for="(available, source) in selected.context.availability" :key="source">{{ availabilityName[source] }}: {{ available ? 'var' : 'yok' }}</span></p>
            <ul v-if="selected.context.technical_evidence.length" class="incident-evidence">
              <li v-for="item in selected.context.technical_evidence" :id="item.evidence_id" :key="item.evidence_id">
                <strong>{{ item.service }} · {{ item.kind === 'span' ? 'İstek izi' : 'Günlük kaydı' }}</strong> · {{ when(item.observed_at) }}
                <small>{{ item.event_code }}<template v-if="item.duration_ms !== null"> · {{ item.duration_ms.toFixed(1) }} ms</template></small>
                <small v-if="item.trace_id">İz: <code>{{ item.trace_id }}</code> <button class="incident-trace-button" type="button" :disabled="traceLoading" @click="emit('inspectTrace', item.trace_id, item.observed_at)">Tüm servislerde ara</button></small>
              </li>
            </ul>
            <LoadingSkeleton v-if="traceLoading" variant="records" :lines="3" label="İlgili servis kayıtları aranıyor" />
            <p v-if="traceError" role="alert">İz kayıtları alınamadı ({{ traceError }}).</p>
            <ol v-if="traceDetail" class="incident-evidence"><li v-for="event in traceDetail.events" :key="event.evidence_id"><strong>{{ event.service }}</strong> · {{ when(event.observed_at) }}<template v-if="event.duration_ms !== null"> · {{ event.duration_ms.toFixed(1) }} ms</template></li></ol>
          </details>
        </section>

        <section class="incident-block dash-rise" style="--rise-delay: 280ms" aria-labelledby="affected-title">
          <h3 id="affected-title">Etkilenenler</h3>
          <RouterLink v-for="service in selected.services" :key="service" class="affected-row" :to="{ name: 'service', params: { name: service } }">
            <strong>{{ service }}</strong><span>{{ serviceRole(service) ?? '' }}</span><span class="dash-arrow" aria-hidden="true">→</span>
          </RouterLink>
        </section>

        <div v-if="selected.status !== 'resolved'" class="incident-actions">
          <button v-if="selected.status === 'open'" type="button" class="dash-btn dash-btn--quiet" :disabled="busy || statusHeld" @click="emit('changeStatus', 'investigating')">{{ statusHeld ? 'İncelemeye alınıyor…' : 'İncelemeye al' }}</button>
          <button type="button" class="dash-btn" :disabled="busy" @click="confirmResolve = true">Çözüldü olarak işaretle</button>
        </div>

        <ConfirmDialog :open="confirmResolve" title="Olay kapatılsın mı?" confirm-label="Evet, kapat" @confirm="resolveConfirmed" @cancel="confirmResolve = false">
          Sorun geri dönerse Sentinel yeni bir olay açar.
        </ConfirmDialog>
      </template>
    </article>
  </section>
</template>

<style scoped>
.incidents { display: grid; grid-template-columns: minmax(22rem, .8fr) minmax(0, 1.7fr); gap: 28px; align-items: start; }
.incident-list { position: sticky; top: 24px; display: grid; gap: 8px; }
.incident-list .segmented { width: 100%; margin-bottom: 8px; }
.incident-list :deep(.segmented button) { gap: 4px; padding: 0 6px; }
.incident-empty { padding: 12px 4px; }
.incident-older { margin-top: 4px; }
.incident-older summary { padding: 10px 4px; color: var(--color-muted); font-size: 14px; font-weight: 600; cursor: pointer; }
.incident-older summary:hover { color: var(--color-ink); }
.incident-older-list { display: grid; gap: 8px; }
.incident-meta { color: var(--color-muted); font-size: 13px; }
.is-open, .is-critical { color: var(--color-warn-ink); font-weight: 700; }
.is-investigating { color: var(--color-primary); font-weight: 700; }
.is-warning { color: var(--color-warn-ink); font-weight: 600; }
.incident-detail { display: grid; gap: 24px; min-width: 0; }
.incident-head { display: grid; gap: 10px; }
.incident-meta { margin: 0; }
.incident-head h2 { margin: 0; color: var(--color-heading); font-size: 20px; font-weight: 650; letter-spacing: -.02em; }
.finding { display: grid; gap: 22px; padding: 26px 28px; border-radius: 18px; background: var(--color-scene); color: var(--color-band-ink); }
.finding-top { display: flex; gap: 22px; align-items: flex-start; }
.finding-main { display: grid; gap: 14px; min-width: 0; }
.finding-say { margin: 0; font-family: var(--font-serif); font-size: clamp(17px, 1.6vw, 20px); line-height: 1.35; }
.finding-facts { display: flex; flex-wrap: wrap; gap: 14px 36px; margin: 0; }
.finding-facts dt { color: var(--color-band-muted); font-size: 12px; }
.finding-facts dd { margin: 4px 0 0; color: var(--color-band-ink); font-size: 15px; font-weight: 600; }
.finding-level { display: flex; align-items: center; gap: 10px; }
.finding-meter { display: inline-flex; gap: 4px; }
.finding-meter i { width: 22px; height: 8px; border-radius: 4px; background: rgba(255, 255, 255, .16); }
.finding-meter i.on { background: #f0b27a; animation: meter-fill 500ms cubic-bezier(.2, .8, .2, 1) backwards; }
.finding-meter i.on:nth-child(2) { animation-delay: 120ms; }
.finding-meter i.on:nth-child(3) { animation-delay: 240ms; }
.finding-how, .finding-muted { margin: 0; color: var(--color-band-muted); font-size: 14px; line-height: 1.55; }
.finding-suggestion { display: grid; gap: 14px; padding-top: 20px; border-top: 1px solid var(--color-band-line); }
.finding-suggestion-head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.finding-suggestion-head h3 { margin: 0; font-size: 15px; font-weight: 650; }
.finding-thinking { margin: 0; color: #cfe2f6; font-size: 15px; animation: dash-pulse .9s ease-in-out infinite alternate; }
.finding-more summary { color: #cfe2f6; font-size: 14px; font-weight: 600; cursor: pointer; }
.finding-more ul { margin: 8px 0 0; padding-left: 20px; color: var(--color-band-muted); line-height: 1.55; }
.finding-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.dash-btn--ghost { min-height: 40px; border: 1px solid rgba(255, 255, 255, .28); background: transparent; color: #fff; }
.dash-btn--ghost:hover:not(:disabled) { background: rgba(255, 255, 255, .1); }
.incident-block { display: grid; gap: 12px; }
.incident-block h3 { margin: 0; color: var(--color-heading); font-size: 17px; font-weight: 650; }
.evidence-plain { width: 100%; border-collapse: collapse; overflow: hidden; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); font-size: 14px; }
.evidence-plain th, .evidence-plain td { padding: 12px 16px; border-bottom: 1px solid var(--color-line); text-align: left; }
.evidence-plain thead th { color: var(--color-muted); font-size: 12px; font-weight: 600; }
.evidence-plain tbody th { font-weight: 600; }
.evidence-plain tr:last-child > * { border-bottom: 0; }
.evidence-plain .is-up { color: var(--color-warn-ink); font-weight: 700; }
.incident-record { padding: 14px 16px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-surface-alt); }
.incident-record summary { color: var(--color-link); font-weight: 650; cursor: pointer; }
.incident-record[open] summary { margin-bottom: 10px; }
.incident-record h4 { margin: 16px 0 6px; font-size: 14px; }
.incident-timeline, .incident-evidence { margin: 0; padding-left: 20px; line-height: 1.55; font-size: 14px; }
.incident-evidence small { display: block; color: var(--color-muted); }
.incident-availability { display: flex; flex-wrap: wrap; gap: 12px; margin: 0; color: var(--color-muted); font-size: 13px; }
.incident-trace-button { border: 0; background: none; color: var(--color-link); font: inherit; text-decoration: underline; cursor: pointer; }
.affected-row { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 14px; padding: 12px 6px; border-bottom: 1px solid var(--color-line); color: var(--color-ink); text-decoration: none; transition: padding 190ms ease, background-color 170ms ease; }
.affected-row:hover { padding-left: 12px; background: var(--color-surface-alt); }
.affected-row span { color: var(--color-muted); font-size: 14px; }
.affected-row:hover .dash-arrow { transform: translateX(4px); }
.incident-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 10px; }
@keyframes meter-fill { from { transform: scaleX(0); transform-origin: left; } }
@media (max-width: 1180px) { .incidents { grid-template-columns: 1fr; } .incident-list { position: static; } }
@media (max-width: 560px) { .finding { padding: 20px; } .finding-top { flex-direction: column; } }
</style>
