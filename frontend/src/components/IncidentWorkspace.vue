<script setup lang="ts">
import { isProviderRetrying } from "../analysis/retry";
import { computed, ref, watch } from "vue";
import { incidentStory } from "../analysis/incident-story";
import type { IncidentDetail, IncidentSummary, TraceDetailResponse } from "../analysis/types";
import ConfirmDialog from "./dashboard/ConfirmDialog.vue";
import EvidenceTable from "./dashboard/EvidenceTable.vue";
import IncidentMetricPanel from "./dashboard/IncidentMetricPanel.vue";
import OwlMark from "./dashboard/OwlMark.vue";

const technicalDetails = ref<HTMLDetailsElement | null>(null);
const showAll = ref(false);
const props = defineProps<{ incidents: IncidentSummary[]; selected: IncidentDetail | null; busy: boolean; analysisWaitLong: boolean; traceDetail: TraceDetailResponse | null; traceLoading: boolean; traceError: string }>();
const visibleIncidents = computed(() => showAll.value ? props.incidents : props.incidents.slice(0, 8));
watch(() => props.incidents, () => { showAll.value = false; });
const emit = defineEmits<{
  inspect: [id: string];
  changeStatus: [status: "investigating" | "resolved"];
  analyze: [];
  refreshDetail: [];
  inspectTrace: [traceId: string, observedAt: string];
}>();

const story = computed(() => (props.selected ? incidentStory(props.selected) : []));
const confirmResolve = ref(false);
watch(() => props.selected?.id, () => { confirmResolve.value = false; });
function resolveConfirmed() {
  confirmResolve.value = false;
  emit("changeStatus", "resolved");
}
const confidence = (value: number) => `%${Math.round((value <= 1 ? value * 100 : value))}`;

const statusName: Record<string, string> = { open: "Açık", investigating: "İnceleniyor", resolved: "Çözüldü" };
const severityName: Record<string, string> = { warning: "Uyarı", critical: "Kritik" };
const eventName: Record<string, string> = { opened: "Olay açıldı", anomaly_linked: "Olağan dışı ölçüm ilişkilendirildi", status_changed: "Durum değişti" };
const availabilityName: Record<string, string> = { metrics: "Ölçümler", logs: "Günlük kayıtları", traces: "İstek izleri", deployments: "Sürüm değişiklikleri" };
const when = (value: string) => new Date(value).toLocaleString("tr-TR");
const evidenceLabel = (id: string) => {
  const context = props.selected?.context;
  const decision = context?.decisions.find((item) => item.evidence_id === id);
  if (decision) return `${decision.service} · ${when(decision.window_start)} · anomali kararı`;
  const technical = context?.technical_evidence.find((item) => item.evidence_id === id);
  if (technical) return `${technical.service} · ${technical.kind === "span" ? "Trace" : "Log"} · ${technical.event_code}`;
  const deployment = context?.deployment_references.find((item) => item.evidence_id === id);
  if (deployment) return `${deployment.service} · deployment ${deployment.deployment_id}`;
  return id;
};
</script>

<template>
  <section class="incident-workspace" :aria-busy="busy">
    <article class="panel incident-list">
      <header class="analysis-panel-header"><div><h2>Olaylar</h2><p>İncelenecek servis sorunları</p></div><span>{{ incidents.length }} olay</span></header>
      <p v-if="!incidents.length" class="empty-state">Seçili servislerde açık veya bu zaman aralığında tamamlanmış olay yok.</p>
      <button v-for="incident in visibleIncidents" :key="incident.id" class="record-row incident-row" :class="{ 'record-row--selected': selected?.id === incident.id }" :aria-pressed="selected?.id === incident.id" @click="emit('inspect', incident.id)">
        <span><strong>{{ incident.root_service }}</strong><small>{{ severityName[incident.severity] ?? incident.severity }} önem düzeyi · {{ statusName[incident.status] }}</small><small>{{ incident.services.length }} servis · Son sinyal {{ when(incident.last_seen_at) }}</small></span>
      </button>
      <button v-if="incidents.length > 8" class="incident-more" type="button" :aria-expanded="showAll" @click="showAll = !showAll">{{ showAll ? 'Daha az göster' : `Tüm olayları göster (${incidents.length})` }}</button>
    </article>

    <article class="panel incident-detail">
      <header class="analysis-panel-header"><div><h2>Olay ayrıntısı</h2><p>Etki, olası neden ve inceleme adımları</p></div></header>
      <p v-if="!selected" class="empty-state">Ayrıntıları ve olası nedeni görmek için listeden bir olay seçin.</p>
      <template v-else>
        <div class="incident-heading"><div><strong>{{ selected.root_service }}</strong><small>{{ selected.services.join(", ") }}</small><small>Başlangıç {{ when(selected.started_at) }} · Son sinyal {{ when(selected.last_seen_at) }}</small></div><span>{{ statusName[selected.status] }}</span></div>
        <div class="incident-summary" aria-label="Olay özeti">
          <p><strong>Önem:</strong> {{ severityName[selected.severity] ?? selected.severity }}</p>
          <p><strong>Etkilenen:</strong> {{ selected.services.length }} servis</p>
          <p><strong>Kanıt:</strong> {{ selected.anomaly_count }} olağan dışı ölçüm<template v-if="selected.context.technical_evidence.length">, {{ selected.context.technical_evidence.length }} ilgili kayıt</template></p>
          <p v-if="!selected.context.availability.metrics" class="incident-caveat">Ölçüm kanıtı eksik. İşlem yapmadan önce olası nedeni doğrulayın.</p>
        </div>
        <section class="incident-story" aria-labelledby="incident-story-title">
          <OwlMark :alert="selected.status !== 'resolved'" :size="56" />
          <div><h3 id="incident-story-title">Ne oldu?</h3><p v-for="sentence in story" :key="sentence">{{ sentence }}</p></div>
        </section>
        <IncidentMetricPanel :incident="selected" />
        <section class="incident-evidence-section" aria-labelledby="incident-evidence-title">
          <h3 id="incident-evidence-title">Kanıtlar</h3>
          <EvidenceTable v-if="selected.context.decisions.length" :decisions="selected.context.decisions" />
          <p v-else class="empty-state">Bu olay için saklanan dedektör kararı yok.</p>
        </section>
        <section class="incident-ai" aria-labelledby="incident-ai-title">
          <div class="incident-ai-heading"><h3 id="incident-ai-title">Yapay zekâ önerisi</h3><span class="incident-ai-badge">Yalnızca tavsiye</span></div>
          <p class="incident-ai-note">İsteğe bağlıdır. Öneri, olayın kanıtlarından kısaltılmış ve maskelenmiş bir özetle hazırlanır; hiçbir işlemi kendiliğinden yapmaz.</p>
          <template v-if="selected.analysis?.status === 'complete' && selected.analysis.result">
            <p class="incident-ai-meta">Model: {{ selected.analysis.provider_model ?? 'bilinmiyor' }} · Güven: {{ confidence(selected.analysis.result.confidence) }} · {{ selected.analysis.result.evidence_ids.length }} kanıta dayanıyor</p>
            <p class="incident-ai-cause">{{ selected.analysis.result.probable_root_cause }}</p>
            <h4>Ne yapmalı?</h4>
            <ol v-if="selected.analysis.result.next_steps.length"><li v-for="item in selected.analysis.result.next_steps" :key="item">{{ item }}</li></ol>
            <p v-else>Önce ilgili servis ölçümlerini ve kayıtları inceleyin.</p>
            <details class="incident-ai-more"><summary>Kanıtları ve diğer olasılıkları gör</summary>
              <h4>Dayandığı kanıtlar</h4><ul><li v-for="id in selected.analysis.result.evidence_ids" :key="id"><a :href="`#${id}`" @click="technicalDetails && (technicalDetails.open = true)">{{ evidenceLabel(id) }}</a></li></ul>
              <h4>Diğer olasılıklar</h4><ul><li v-for="item in selected.analysis.result.alternative_hypotheses" :key="item">{{ item }}</li></ul>
            </details>
            <p class="incident-ai-note">Bu öneri mevcut kanıtlara dayanıyor. Olayı kapatmadan önce sonucu doğrulayın.</p>
            <button class="secondary-button" type="button" :disabled="busy" @click="emit('analyze')">Yeni analiz iste</button>
          </template>
          <template v-else-if="selected.analysis?.status === 'pending'">
            <p role="status">{{ analysisWaitLong ? 'Analiz beklenenden uzun sürüyor. Durumu yenileyin. Sonuç hâlâ yoksa biraz sonra tekrar deneyin.' : isProviderRetrying(selected.analysis) ? 'Sağlayıcı şu an yoğun. Sentinel birazdan yeniden deneyecek.' : 'Analiz hazırlanıyor. Sonuç hazır olunca bu alan kendiliğinden güncellenecek.' }}</p>
            <button class="secondary-button" type="button" :disabled="busy" @click="emit('refreshDetail')">Sonucu kontrol et</button>
          </template>
          <template v-else>
            <p v-if="selected.analysis?.status === 'failed'" class="incident-caveat" role="status">Analiz tamamlanamadı. {{ selected.analysis.failure_code === 'analysis_provider_not_configured' ? 'LLM sağlayıcısı henüz yapılandırılmadı.' : 'Bir süre sonra tekrar deneyin.' }}</p>
            <p v-else>İlgili ölçüm ve kayıtları kullanarak olası nedeni ve ilk inceleme adımlarını oluşturun.</p>
            <button class="incident-ai-button" type="button" :disabled="busy || !selected.context.evidence_ids.length" @click="emit('analyze')">{{ selected.analysis?.status === 'failed' ? 'Tekrar dene' : 'Olası nedeni incele' }}</button>
            <p v-if="!selected.context.evidence_ids.length" class="incident-caveat">Analiz için henüz kanıt yok.</p>
          </template>
        </section>
        <div v-if="selected.status !== 'resolved'" class="incident-actions">
          <button v-if="selected.status === 'open'" class="secondary-button" :disabled="busy" @click="emit('changeStatus', 'investigating')">İncelemeye al</button>
          <button class="secondary-button" :disabled="busy" @click="confirmResolve = true">Çözüldü olarak işaretle</button>
        </div>
        <details class="incident-technical"><summary>Zaman çizelgesini göster ({{ selected.timeline.length }})</summary>
        <ol class="incident-timeline"><li v-for="(event, index) in selected.timeline" :key="index"><strong>{{ eventName[event.event_type] ?? event.event_type }}</strong><small>{{ when(event.occurred_at) }}</small><span v-if="event.details.rule">{{ event.details.rule === 'dependency_within_15m' ? 'Bağımlı servis · 15 dk' : 'Aynı servis · 15 dk' }}</span></li></ol>
        </details>
        <details ref="technicalDetails" class="incident-technical"><summary>Günlük kayıtlarını ve istek izlerini göster</summary>
        <h3>İlgili kayıtlar</h3>
        <p class="incident-availability"><span v-for="(available, source) in selected.context.availability" :key="source">{{ availabilityName[source] }}: {{ available ? 'var' : 'yok' }}</span></p>
        <ul v-if="selected.context.technical_evidence.length" class="incident-evidence"><li v-for="item in selected.context.technical_evidence" :id="item.evidence_id" :key="item.evidence_id"><strong>{{ item.service }} · {{ item.kind === 'span' ? 'İstek izi' : 'Günlük kaydı' }}</strong> · {{ when(item.observed_at) }}<small>{{ item.event_code }}<template v-if="item.duration_ms !== null"> · {{ item.duration_ms.toFixed(1) }} ms</template></small><small v-if="item.trace_id">İz: {{ item.trace_id }} <button class="incident-trace-button" type="button" :disabled="traceLoading" @click="emit('inspectTrace', item.trace_id, item.observed_at)">Tüm servislerde ara</button></small><small v-if="item.deployment_id">Sürüm: {{ item.deployment_id }}</small></li></ul>
        <p v-else class="empty-state">Bu aralıkta saklanan teknik log veya span kaydı yok.</p>
        <p v-if="traceLoading" role="status">İlgili servis kayıtları aranıyor…</p>
        <p v-if="traceError" role="alert">İz kayıtları alınamadı ({{ traceError }}).</p>
        <div v-if="traceDetail" class="incident-trace-result" aria-label="İstek izi sonuçları"><h4>İlgili servis kayıtları</h4><p v-if="!traceDetail.events.length">Bu iz için saklanan kayıt bulunamadı.</p><p v-if="traceDetail.truncated">İlk 200 kayıt gösteriliyor.</p><ol><li v-for="event in traceDetail.events" :key="event.evidence_id"><strong>{{ event.service }}</strong> · {{ when(event.observed_at) }} · {{ event.kind === 'span' ? 'İstek süresi' : 'İstek kaydı' }}<template v-if="event.duration_ms !== null"> · {{ event.duration_ms.toFixed(1) }} ms</template></li></ol></div>
        <template v-if="selected.context.deployment_references.length"><h3>Deployment referansları</h3><ul class="incident-evidence"><li v-for="item in selected.context.deployment_references" :id="item.evidence_id" :key="item.evidence_id"><strong>{{ item.service }}</strong> · {{ item.deployment_id }}<small>{{ when(item.observed_at) }} · {{ item.evidence_id }}</small></li></ul></template>
        </details>
        <ConfirmDialog :open="confirmResolve" title="Olay çözüldü olarak kapatılsın mı?" confirm-label="Evet, çözüldü" @confirm="resolveConfirmed" @cancel="confirmResolve = false">
          {{ selected.root_service }} olayı kapatılacak ve bu işlem geri alınamaz. Ölçümlerin normale döndüğünü ve önerinin doğrulandığını kontrol ettiyseniz devam edin.
        </ConfirmDialog>
      </template>
    </article>
  </section>
</template>

<style scoped>
.incident-workspace { display: grid; grid-template-columns: minmax(19rem, .9fr) minmax(26rem, 1.4fr); gap: 1.5rem; align-items: start; }
.incident-list, .incident-detail { min-width: 0; }
.incident-row { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 1rem; text-align: left; }
.incident-more { width: 100%; min-height: 44px; margin-top: .75rem; border: 1px solid var(--color-control-line); border-radius: .5rem; background: var(--color-card); color: var(--color-primary); font-weight: 700; cursor: pointer; }
.incident-more:hover { background: var(--color-surface-alt); }
.incident-row small, .incident-heading small, .incident-evidence small { display: block; color: var(--color-muted); margin-top: .3rem; overflow-wrap: anywhere; }
.incident-heading { display: flex; justify-content: space-between; gap: 1rem; padding: 1rem 0; border-bottom: 1px solid var(--color-line); }
.incident-heading > div { min-width: 0; }
.incident-actions { display: flex; flex-wrap: wrap; gap: .6rem; margin: 1rem 0; }
.incident-detail h3 { margin: 1.6rem 0 .7rem; }
.incident-timeline, .incident-evidence { padding-left: 1.4rem; }
.incident-timeline li, .incident-evidence li { margin: .65rem 0; line-height: 1.45; }
.incident-timeline small { display: block; color: var(--color-muted); }
.incident-availability { display: flex; flex-wrap: wrap; gap: .65rem; }
.incident-trace-button { margin-left: .5rem; border: 0; background: none; color: var(--color-primary); text-decoration: underline; cursor: pointer; font: inherit; }
.incident-trace-result { margin: 1rem 0; padding: 1rem; border: 1px solid var(--color-line); border-radius: .5rem; }
.incident-summary { margin-top: 1rem; padding: 1rem; background: var(--color-surface-alt); border: 1px solid var(--color-line); border-radius: .5rem; }
.incident-summary p { margin: .35rem 0; line-height: 1.5; }
.incident-caveat { color: #76510f; }
.incident-ai { margin: 1.25rem 0; padding: 1.25rem; border: 2px solid #a1b0c2; border-left: 6px solid var(--color-primary); border-radius: .75rem; background: var(--color-surface-alt); overflow-wrap: anywhere; }
.incident-ai-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: .75rem; flex-wrap: wrap; }
.incident-ai-heading h3 { margin: 0; font-size: 1.15rem; }
.incident-ai p { line-height: 1.5; }
.incident-ai-cause { font-size: 1.05rem; font-weight: 650; color: var(--color-ink); }
.incident-ai h4 { margin: 1.15rem 0 .35rem; }
.incident-ai ol, .incident-ai ul { padding-left: 1.4rem; line-height: 1.5; }
.incident-ai li { margin: .4rem 0; }
.incident-ai-note { color: var(--color-muted); font-size: .88rem; }
.incident-ai-badge { display: inline-flex; align-items: center; min-height: 24px; padding: 0 10px; border: 1px solid var(--color-control-line); border-radius: 999px; color: var(--color-muted); font-size: .75rem; font-weight: 700; }
.incident-ai-meta { margin: .4rem 0 0; color: var(--color-muted); font-size: .82rem; }
.incident-story { display: flex; gap: 1rem; align-items: flex-start; margin: 1.25rem 0 0; padding: 1rem 1.1rem; border-radius: .75rem; background: var(--color-surface-alt); border: 1px solid var(--color-line); }
.incident-story h3 { margin: 0 0 .4rem; font-size: 1.05rem; color: var(--color-heading); }
.incident-story p { margin: .2rem 0; line-height: 1.5; color: var(--color-ink); }
.incident-evidence-section h3 { margin: 1.25rem 0 .7rem; }
.incident-ai-more { margin-top: 1rem; }
.incident-ai-more summary { cursor: pointer; font-weight: 700; color: var(--color-primary); }
.incident-ai-more a { color: var(--color-link); text-decoration: underline; }
.incident-ai-button { min-height: 46px; border: 0; border-radius: .5rem; background: var(--color-primary); color: var(--color-on-primary); padding: 0 1.1rem; font-weight: 750; cursor: pointer; }
.incident-ai-button:hover:not(:disabled) { background: var(--color-primary-hover); }
.incident-ai-button:disabled { opacity: .55; cursor: not-allowed; }
.incident-technical { margin: 1.25rem 0; border: 1px solid var(--color-line); border-radius: .5rem; padding: .8rem 1rem; }
.incident-technical summary { cursor: pointer; font-weight: 700; }
.incident-evidence li:target { outline: 2px solid #224774; outline-offset: .3rem; }
@media (max-width: 900px) { .incident-workspace { grid-template-columns: 1fr; } }
</style>
