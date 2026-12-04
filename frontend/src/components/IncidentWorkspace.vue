<script setup lang="ts">
import { computed, ref, toRef, watch } from "vue";

import { incidentStory } from "../analysis/incident-story";
import { isProviderRetrying } from "../analysis/retry";
import { detectedAt, detectorsAgree, deviationLevel, evidenceRows, filterIncidents, INCIDENT_TABS, incidentShortTitle, STATUS_LABEL, type IncidentTab } from "../analysis/sentinel-finding";
import type { IncidentDetail, IncidentSummary, TraceDetailResponse } from "../analysis/types";
import { useEvidenceBaselines } from "../analysis/use-baselines";
import { serviceRole } from "../telemetry/service-view";
import LoadingSkeleton from "./LoadingSkeleton.vue";
import ConfirmDialog from "./dashboard/ConfirmDialog.vue";
import DriftShapes from "./dashboard/DriftShapes.vue";
import EvidenceTable from "./dashboard/EvidenceTable.vue";
import IncidentMetricPanel from "./dashboard/IncidentMetricPanel.vue";
import OwlMark from "./dashboard/OwlMark.vue";
import SegmentedTabs from "./dashboard/SegmentedTabs.vue";
import StepReveal from "./dashboard/StepReveal.vue";

const props = defineProps<{ incidents: IncidentSummary[]; selected: IncidentDetail | null; busy: boolean; detailLoading?: boolean; statusHeld: boolean; analysisWaitLong: boolean; traceDetail: TraceDetailResponse | null; traceLoading: boolean; traceError: string }>();
const emit = defineEmits<{
  inspect: [id: string];
  changeStatus: [status: "investigating" | "resolved"];
  analyze: [];
  refreshDetail: [];
  inspectTrace: [traceId: string, observedAt: string];
}>();

const tab = ref<IncidentTab>("all");
const tabs = computed(() => INCIDENT_TABS.map((item) => ({ ...item, count: filterIncidents(props.incidents, item.value).length })));
const visible = computed(() => filterIncidents(props.incidents, tab.value));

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
  return incident.status === "resolved" ? `${clock(incident.started_at)}’de başladı · ${span} sürdü` : `${clock(incident.started_at)}’de başladı · ${span}dır sürüyor`;
});
const title = computed(() => {
  const incident = props.selected;
  if (!incident) return "";
  return incident.status === "resolved" ? `${incident.root_service} servisindeki sapma kapandı` : `${incident.root_service} servisinde sapma`;
});
const finding = computed(() => result.value?.probable_root_cause ?? `${props.selected?.root_service} servisinin ölçümleri olağan davranışından ayrıldı.`);
const confidence = (value: number) => `%${Math.round(value <= 1 ? value * 100 : value)}`;
const eventName: Record<string, string> = { opened: "Olay açıldı", anomaly_linked: "Ölçüm olaya bağlandı", status_changed: "Durum değişti" };
const availabilityName: Record<string, string> = { metrics: "Ölçümler", logs: "Günlük kayıtları", traces: "İstek izleri", deployments: "Sürüm değişiklikleri" };
</script>

<template>
  <section class="incidents" :aria-busy="busy">
    <section class="incident-list" aria-label="Olay listesi">
      <SegmentedTabs v-model="tab" :options="tabs" label="Olay durumu" />
      <p v-if="!visible.length" class="dash-note incident-empty">{{ incidents.length ? "Bu sekmede olay yok." : "Son 24 saatte olay yok. Sentinel bir sapma yakaladığında burada görünür." }}</p>
      <button v-for="(incident, index) in visible" :key="incident.id" type="button" class="incident-row dash-rise" :style="{ '--rise-delay': `${index * 40}ms` }" :class="{ 'is-selected': selected?.id === incident.id }" :aria-current="selected?.id === incident.id ? 'true' : undefined" @click="emit('inspect', incident.id)">
        <span class="incident-row-meta"><span :class="`is-${incident.status}`">{{ STATUS_LABEL[incident.status] }}</span> · {{ when(incident.started_at) }}</span>
        <strong>{{ incidentShortTitle(incident) }}</strong>
        <span v-if="incident.analysis_status === 'complete'" class="incident-row-flag"><OwlMark :size="16" /> Sentinel’in önerisi var</span>
      </button>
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
              <p class="finding-how">Sentinel bu dakikanın ölçümlerini servisin olağan davranışıyla karşılaştırdı ve diğer dakikalardan belirgin biçimde farklı buldu.<template v-if="agree"> Sentinel iki ayrı yoldan baktı, ikisi de aynı dakikayı gösterdi.</template></p>
            </div>
          </div>

          <div class="finding-suggestion" aria-live="polite">
            <div class="finding-suggestion-head"><h3>Öneri</h3><span>Öneri, kesin değil</span></div>
            <template v-if="result">
              <StepReveal v-if="result.next_steps.length" :steps="result.next_steps" :reveal-key="analysis!.id" />
              <p v-else class="finding-muted">Önce ilgili servis ölçümlerini ve kayıtları inceleyin.</p>
              <p class="finding-muted">{{ analysis!.provider_model ?? 'Model bilinmiyor' }} · Güven {{ confidence(result.confidence) }} · {{ result.evidence_ids.length }} kanıta dayanıyor</p>
              <details v-if="result.alternative_hypotheses.length" class="finding-more"><summary>Diğer olasılıklar</summary><ul><li v-for="item in result.alternative_hypotheses" :key="item">{{ item }}</li></ul></details>
            </template>
            <template v-else-if="analysis?.status === 'pending'">
              <p class="finding-thinking" role="status">{{ analysisWaitLong ? 'Analiz beklenenden uzun sürüyor. Biraz sonra yeniden kontrol edin.' : isProviderRetrying(analysis) ? 'Sağlayıcı şu an yoğun. Sentinel birazdan yeniden deneyecek.' : 'Sentinel düşünüyor…' }}</p>
              <LoadingSkeleton variant="lines" :lines="3" label="Öneri hazırlanıyor" />
            </template>
            <p v-else-if="analysis?.status === 'failed'" class="finding-muted" role="status">Öneri hazırlanamadı. {{ analysis.failure_code === 'analysis_provider_not_configured' ? 'Öneri sağlayıcısı henüz yapılandırılmadı.' : 'Bir süre sonra tekrar deneyin.' }}</p>
            <p v-else class="finding-muted">Sentinel, bu olayın özetinden ne yapılabileceğini önerebilir.</p>
            <div class="finding-actions">
              <span class="finding-muted">Yalnızca olayın özeti gönderilir, kişisel veri yok.</span>
              <button v-if="analysis?.status === 'pending'" type="button" class="dash-btn dash-btn--ghost" :disabled="busy" @click="emit('refreshDetail')">Durumu yenile</button>
              <button v-else type="button" class="dash-btn dash-btn--ghost" :disabled="busy || !selected.context.evidence_ids.length" @click="emit('analyze')">{{ result ? 'Yeniden öner' : analysis?.status === 'failed' ? 'Tekrar dene' : 'Sentinel’den öneri iste' }}</button>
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
            <p class="dash-note">Karar, olayın başladığı dakikanın ölçümlerine, Sentinel’in kullandığı modelin sürümüne ve ayarlara bağlı olarak kaydedildi.</p>
            <EvidenceTable v-if="selected.context.decisions.length" :decisions="selected.context.decisions" />
            <h4>Zaman çizelgesi</h4>
            <ol class="incident-timeline"><li v-for="(event, index) in selected.timeline" :key="index"><strong>{{ eventName[event.event_type] ?? event.event_type }}</strong> · {{ when(event.occurred_at) }}<template v-if="event.actor"> · {{ event.actor }}</template></li></ol>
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
.incidents { display: grid; grid-template-columns: minmax(18rem, .8fr) minmax(0, 1.7fr); gap: 28px; align-items: start; }
.incident-list { position: sticky; top: 24px; display: grid; gap: 8px; }
.incident-list .segmented { margin-bottom: 8px; }
.incident-empty { padding: 12px 4px; }
.incident-row { display: grid; gap: 6px; width: 100%; padding: 14px 16px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); color: var(--color-ink); text-align: left; cursor: pointer; transition: border-color 170ms ease, transform 190ms ease, box-shadow 190ms ease, background-color 170ms ease; }
.incident-row:hover { border-color: var(--color-line-strong); transform: translateX(3px); box-shadow: 0 5px 14px rgba(20, 55, 95, .08); }
.incident-row.is-selected { border-color: var(--color-heading); box-shadow: inset 3px 0 0 var(--color-heading); }
.incident-row strong { font-size: 15px; font-weight: 650; }
.incident-row-meta, .incident-meta { color: var(--color-muted); font-size: 13px; }
.is-open, .is-critical { color: var(--color-warn-ink); font-weight: 700; }
.is-investigating { color: var(--color-primary); font-weight: 700; }
.is-warning { color: var(--color-warn-ink); font-weight: 600; }
.incident-row-flag { display: inline-flex; align-items: center; gap: 6px; color: var(--color-heading); font-size: 13px; font-weight: 600; }
.incident-detail { display: grid; gap: 24px; min-width: 0; }
.incident-head { display: grid; gap: 10px; }
.incident-meta { margin: 0; }
.incident-head h2 { margin: 0; color: var(--color-heading); font-size: 24px; font-weight: 650; letter-spacing: -.02em; }
.finding { display: grid; gap: 22px; padding: 26px 28px; border-radius: 18px; background: var(--color-scene); color: var(--color-band-ink); }
.finding-top { display: flex; gap: 22px; align-items: flex-start; }
.finding-main { display: grid; gap: 14px; min-width: 0; }
.finding-say { margin: 0; font-family: var(--font-serif); font-size: clamp(20px, 2vw, 24px); line-height: 1.35; }
.finding-facts { display: flex; flex-wrap: wrap; gap: 14px 36px; margin: 0; }
.finding-facts dt { color: var(--color-band-muted); font-size: 12px; }
.finding-facts dd { margin: 4px 0 0; font-size: 15px; font-weight: 600; }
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
.finding-suggestion-head span { color: #f0b27a; font-size: 12px; font-weight: 600; }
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
@media (max-width: 980px) { .incidents { grid-template-columns: 1fr; } .incident-list { position: static; } }
@media (max-width: 560px) { .finding { padding: 20px; } .finding-top { flex-direction: column; } }
</style>
