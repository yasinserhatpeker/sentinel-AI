<script setup lang="ts">
import { atClock } from "../../telemetry/clock-suffix";
import { defineCopy, intlLocale } from "../../i18n";
import { computed, ref, toRef, watch } from "vue";

import { incidentStory } from "../../incidents/incident-story";
import { timelineEntries } from "../../incidents/incident-timeline";
import { isProviderRetrying } from "../../incidents/retry";
import { incidentSuggestion } from "../../incidents/suggestion";
import { detectedAt, detectorsAgree, deviationLevel, evidenceRows, filterIncidents, incidentTabs, splitByAge, startingTab, statusLabel, type IncidentTab } from "../../incidents/sentinel-finding";
import type { IncidentDetail, IncidentSummary, TraceDetailResponse } from "../../incidents/types";
import { useEvidenceBaselines } from "../../incidents/use-baselines";
import { serviceRole } from "../../telemetry/service-view";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import EvidenceTable from "./EvidenceTable.vue";
import IncidentMetricPanel from "./IncidentMetricPanel.vue";
import IncidentRow from "./IncidentRow.vue";
import OwlMark from "../shared/OwlMark.vue";
import SegmentedTabs from "./SegmentedTabs.vue";
import SpreadDiagram from "./SpreadDiagram.vue";
import StepReveal from "./StepReveal.vue";
import { useOverviewStore } from "../../stores/overview";

const props = defineProps<{ incidents: IncidentSummary[]; selected: IncidentDetail | null; busy: boolean; detailLoading?: boolean; missing?: string; statusHeld: boolean; analysisWaitLong: boolean; canChangeStatus?: boolean; traceDetail: TraceDetailResponse | null; traceLoading: boolean; traceError: string }>();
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
// The list follows the data until the reader picks a tab, so the selected incident is always in view.
const tabPicked = ref(false);
const pickTab = (value: IncidentTab) => { tabPicked.value = true; tab.value = value; };
watch(() => [props.incidents, props.selected?.id] as const, ([list, id]) => {
  if (!tabPicked.value && list.length) tab.value = startingTab(list, id ?? null);
}, { immediate: true });
const tabs = computed(() => incidentTabs().map((item) => ({ ...item, count: filterIncidents(props.incidents, item.value).length })));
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
const suggestion = computed(() => (props.selected ? incidentSuggestion(props.selected) : null));
const result = computed(() => suggestion.value?.result ?? null);

const confirmResolve = ref(false);
watch(() => props.selected?.id, () => { confirmResolve.value = false; });
function resolveConfirmed() {
  confirmResolve.value = false;
  emit("changeStatus", "resolved");
}

const clock = (value: string) => new Date(value).toLocaleTimeString(intlLocale(), { hour: "2-digit", minute: "2-digit" });
const when = (value: string) => {
  const date = new Date(value);
  const today = new Date();
  return date.toDateString() === today.toDateString() ? copy().today(clock(value)) : date.toLocaleString(intlLocale(), { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
};
const timeline = computed(() => {
  const incident = props.selected;
  if (!incident) return "";
  const end = incident.resolved_at ?? (incident.status === "resolved" ? incident.last_seen_at : new Date().toISOString());
  const minutes = Math.max(1, Math.round((Date.parse(end) - Date.parse(incident.started_at)) / 60_000));
  return copy().span(clock(incident.started_at), minutes, incident.status === "resolved");
});
const title = computed(() => {
  const incident = props.selected;
  if (!incident) return "";
  return incident.status === "resolved" ? copy().closedTitle(incident.root_service) : copy().openTitle(incident.root_service);
});
const finding = computed(() => result.value?.probable_root_cause ?? copy().defaultFinding(props.selected?.root_service ?? ""));
const entries = computed(() => (props.selected ? timelineEntries(props.selected) : []));
const availabilityName = computed(() => copy().availability);

const copy = defineCopy({
  tr: {
    today: (time: string) => `bugün ${time}`,
    span: (start: string, minutes: number, resolved: boolean) => {
      const hours = Math.round(minutes / 60);
      return resolved
        ? `${atClock(start)} başladı · ${minutes >= 120 ? `${hours} saat` : `${minutes} dakika`} sürdü`
        : `${atClock(start)} başladı · ${minutes >= 120 ? `${hours} saattir` : `${minutes} dakikadır`} sürüyor`;
    },
    closedTitle: (service: string) => `${service} servisindeki sapma kapandı`,
    openTitle: (service: string) => `${service} servisinde sapma`,
    defaultFinding: (service: string) => `${service} servisinin ölçümleri olağan davranışından ayrıldı.`,
    availability: { metrics: "Ölçümler", logs: "Günlük kayıtları", traces: "İstek izleri", deployments: "Sürüm değişiklikleri" } as Record<string, string>,
    list: "Olay listesi", statusTabs: "Olay durumu",
    emptyTab: "Bu sekmede olay yok.", empty: "Son 24 saatte olay yok. Sentinel bir sapma yakalarsa burada görürsünüz.",
    emptyRecent: "Son 24 saatte bu sekmede olay yok.",
    older: (count: number) => `Daha eski olaylar (${count})`,
    loadingIncident: "Olay yükleniyor", loadingMetrics: "Olay ölçümleri yükleniyor", loadingEvidence: "Olay kanıtları yükleniyor",
    pick: "Ayrıntıyı görmek için listeden bir olay seçin.",
    critical: "Kritik", warning: "Uyarı",
    findingTitle: "Sentinel’in bulgusu", detected: "Tespit", level: "Sapma düzeyi",
    how: "Sentinel bu dakikayı servisin alışılmış davranışıyla karşılaştırdı ve belirgin biçimde farklı buldu.",
    agree: "Sentinel iki ayrı yoldan baktı, ikisi de aynı dakikayı gösterdi.",
    next: "Ne yapılabilir", noSteps: "Önce ilgili servis ölçümlerini ve kayıtları inceleyin.",
    basedOn: (count: number) => `${count} kanıta dayanıyor`,
    alternatives: "Başka olası nedenler",
    slow: "Bu biraz uzun sürdü. Birazdan yeniden bakın.", retrying: "Sentinel birazdan yeniden deneyecek.", looking: "Sentinel olaya bakıyor…",
    reviewing: "Sentinel inceliyor",
    failed: "Şu an hazırlanamadı.", notEnabled: "Bu özellik henüz açık değil.", tryLater: "Biraz sonra yeniden deneyin.",
    outdated: "Bu öneri yazıldıktan sonra olay büyüdü. Güncel bulgularla yeniden inceletin.",
    refresh: "Durumu yenile", again: "Yeniden incele", retry: "Tekrar dene", ask: "Sentinel incelesin",
    evidence: "Kanıtlar", measurement: "Ölçüm", now: "Şimdi", usual: "Normalde", change: "Değişim",
    noMeasurements: "Bu olay için saklanan ölçüm yok.",
    record: "Karar kaydı", recordNote: "Sentinel bu kararı, olayın başladığı dakikanın ölçümleriyle birlikte kaydetti. Neden uyardığını burada sonradan da görebilirsiniz.",
    timeline: "Zaman çizelgesi", related: "İlgili kayıtlar", yes: "var", no: "yok",
    spanKind: "İstek izi", log: "Günlük kaydı", searchAll: "Bu isteği tüm servislerde izle",
    codes: { "http.server": "Gelen istek", "http.client": "Giden istek" } as Record<string, string>,
    searching: "İlgili servis kayıtları aranıyor", traceError: (code: string) => `İz kayıtları alınamadı (${code}).`,
    affected: "Etkilenenler", taking: "İncelemeye alınıyor…", take: "İncelemeye al", resolve: "Çözüldü olarak işaretle",
    closeTitle: "Olay kapatılsın mı?", closeConfirm: "Evet, kapat", closeBody: "Sorun geri dönerse Sentinel yeni bir olay açar.",
  },
  en: {
    today: (time: string) => `today ${time}`,
    span: (start: string, minutes: number, resolved: boolean) => {
      const hours = Math.round(minutes / 60);
      const length = minutes >= 120 ? `${hours} hours` : minutes === 1 ? "1 minute" : `${minutes} minutes`;
      return resolved ? `Started at ${start} · lasted ${length}` : `Started at ${start} · ongoing for ${length}`;
    },
    closedTitle: (service: string) => `Deviation in ${service} is over`,
    openTitle: (service: string) => `Deviation in ${service}`,
    defaultFinding: (service: string) => `${service}'s measurements moved away from its usual behavior.`,
    availability: { metrics: "Measurements", logs: "Logs", traces: "Traces", deployments: "Releases" },
    list: "Incident list", statusTabs: "Incident status",
    emptyTab: "No incidents in this tab.", empty: "No incidents in the last 24 hours. If Sentinel catches a deviation, you'll see it here.",
    emptyRecent: "No incidents in this tab in the last 24 hours.",
    older: (count: number) => `Older incidents (${count})`,
    loadingIncident: "Loading incident", loadingMetrics: "Loading incident measurements", loadingEvidence: "Loading incident evidence",
    pick: "Pick an incident from the list to see the details.",
    critical: "Critical", warning: "Warning",
    findingTitle: "Sentinel's finding", detected: "Detected", level: "Deviation level",
    how: "Sentinel compared this minute with the service's usual behavior and found it clearly different.",
    agree: "Sentinel looked at it two different ways, and both pointed to the same minute.",
    next: "What you can do", noSteps: "Start by reviewing the related service measurements and records.",
    basedOn: (count: number) => (count === 1 ? "Based on 1 piece of evidence" : `Based on ${count} pieces of evidence`),
    alternatives: "Other possible causes",
    slow: "This is taking a while. Check back shortly.", retrying: "Sentinel will try again shortly.", looking: "Sentinel is looking into it…",
    reviewing: "Sentinel is reviewing",
    failed: "Couldn't prepare it right now.", notEnabled: "This feature isn't turned on yet.", tryLater: "Try again in a moment.",
    outdated: "The incident grew after this suggestion was written. Ask for a new review with the current findings.",
    refresh: "Refresh status", again: "Review again", retry: "Try again", ask: "Ask Sentinel to review",
    evidence: "Evidence", measurement: "Measurement", now: "Now", usual: "Usually", change: "Change",
    noMeasurements: "No stored measurements for this incident.",
    record: "Decision record", recordNote: "Sentinel saved this decision with the measurements of the minute the incident started, so you can see later why it raised it.",
    timeline: "Timeline", related: "Related records", yes: "available", no: "none",
    spanKind: "Trace", log: "Log", searchAll: "Follow this request across services",
    codes: { "http.server": "Incoming request", "http.client": "Outgoing request" },
    searching: "Searching related service records", traceError: (code: string) => `Couldn't load the trace records (${code}).`,
    affected: "Affected services", taking: "Moving to investigating…", take: "Start investigating", resolve: "Mark as resolved",
    closeTitle: "Close this incident", closeConfirm: "Yes, close it", closeBody: "If the problem comes back, Sentinel will open a new incident.",
  },
});
</script>

<template>
  <section class="incidents" :aria-busy="busy">
    <section class="incident-list" :aria-label="copy().list">
      <SegmentedTabs :model-value="tab" :options="tabs" :label="copy().statusTabs" @update:model-value="pickTab" />
      <p v-if="!visible.length" class="dash-note incident-empty">{{ incidents.length ? copy().emptyTab : copy().empty }}</p>
      <p v-if="visible.length && !groups.recent.length" class="dash-note incident-empty">{{ copy().emptyRecent }}</p>
      <div v-if="groups.recent.length" class="incident-stack">
        <IncidentRow v-for="(incident, index) in groups.recent" :key="incident.id" :incident="incident" :selected="selected?.id === incident.id" :when="when(incident.started_at)" :delay="Math.min(index, 8) * 40" @inspect="emit('inspect', $event)" />
      </div>
      <details v-if="groups.older.length" class="incident-older" :open="olderOpen" @toggle="olderOpen = ($event.target as HTMLDetailsElement).open">
        <summary>{{ copy().older(groups.older.length) }}</summary>
        <div class="incident-older-list incident-stack">
          <IncidentRow v-for="incident in groups.older" :key="incident.id" :incident="incident" :selected="selected?.id === incident.id" :when="when(incident.started_at)" :delay="0" @inspect="emit('inspect', $event)" />
        </div>
      </details>
    </section>

    <article class="incident-detail">
      <div v-if="detailLoading" class="incident-detail-skeleton">
        <LoadingSkeleton variant="lines" :lines="3" :label="copy().loadingIncident" />
        <LoadingSkeleton variant="chart" :label="copy().loadingMetrics" />
        <LoadingSkeleton variant="records" :lines="3" :label="copy().loadingEvidence" />
      </div>
      <p v-else-if="missing" class="dash-notice dash-notice--error" role="alert">{{ missing }}</p>
      <p v-else-if="!selected" class="dash-note incident-empty">{{ copy().pick }}</p>
      <template v-else>
        <header class="incident-head dash-rise">
          <p class="incident-meta"><span :class="`is-${selected.severity}`">{{ selected.severity === 'critical' ? copy().critical : copy().warning }}</span> · {{ statusLabel(selected.status) }} · {{ timeline }}</p>
          <h2>{{ title }}</h2>
          <p class="dash-note">{{ story }}</p>
          <SpreadDiagram v-if="selected.services.length > 1 && dependencies.length" :incident="selected" :dependencies="dependencies" />
        </header>

        <section class="finding dash-scene dash-rise" style="--rise-delay: 80ms" aria-labelledby="finding-title">
          <div class="finding-top">
            <OwlMark :alert="selected.status !== 'resolved'" :size="72" />
            <div class="finding-main">
              <h3 id="finding-title" class="sr-only">{{ copy().findingTitle }}</h3>
              <p class="finding-say">{{ finding }}</p>
              <dl class="finding-facts">
                <div><dt>{{ copy().detected }}</dt><dd>{{ detectedAt(selected) }}</dd></div>
                <div>
                  <dt>{{ copy().level }}</dt>
                  <dd class="finding-level"><span class="finding-meter" :aria-label="`${level.step} / 3`"><i v-for="step in 3" :key="step" :class="{ on: step <= level.step }" /></span>{{ level.label }}</dd>
                </div>
              </dl>
              <p class="finding-how">{{ agree ? `${copy().how} ${copy().agree}` : copy().how }}</p>
            </div>
          </div>

          <div class="finding-suggestion" aria-live="polite">
            <div class="finding-suggestion-head"><h3>{{ copy().next }}</h3></div>
            <template v-if="suggestion?.pending">
              <p class="finding-thinking" role="status">{{ analysisWaitLong ? copy().slow : isProviderRetrying(analysis) ? copy().retrying : copy().looking }}</p>
              <LoadingSkeleton variant="lines" :lines="3" :label="copy().reviewing" />
            </template>
            <template v-else-if="result">
              <p v-if="suggestion?.outdated" class="finding-outdated" role="status">{{ copy().outdated }}</p>
              <StepReveal v-if="result.next_steps.length" :steps="result.next_steps" :reveal-key="suggestion!.key" />
              <p v-else class="finding-muted">{{ copy().noSteps }}</p>
              <p class="finding-muted">{{ copy().basedOn(result.evidence_ids.length) }}</p>
              <details v-if="result.alternative_hypotheses.length" class="finding-more"><summary>{{ copy().alternatives }}</summary><ul><li v-for="item in result.alternative_hypotheses" :key="item">{{ item }}</li></ul></details>
              <p v-if="suggestion?.failed" class="finding-muted" role="status">{{ copy().failed }} {{ copy().tryLater }}</p>
            </template>
            <p v-else-if="suggestion?.failed" class="finding-muted" role="status">{{ copy().failed }} {{ analysis?.failure_code === 'analysis_provider_not_configured' ? copy().notEnabled : copy().tryLater }}</p>
            <p v-else class="finding-muted">{{ copy().noSteps }}</p>
            <div v-if="suggestion?.canAsk" class="finding-actions">
              <button v-if="suggestion.pending" type="button" class="dash-btn dash-btn--ghost" :disabled="busy" @click="emit('refreshDetail')">{{ copy().refresh }}</button>
              <button v-else type="button" class="dash-btn dash-btn--ghost" :disabled="busy || !selected.context.evidence_ids.length" @click="emit('analyze')">{{ analysis?.status === 'complete' ? copy().again : analysis?.status === 'failed' ? copy().retry : copy().ask }}</button>
            </div>
          </div>
        </section>

        <IncidentMetricPanel class="dash-rise" style="--rise-delay: 160ms" :incident="selected" />

        <section class="incident-block dash-rise" style="--rise-delay: 220ms" aria-labelledby="evidence-title">
          <h3 id="evidence-title">{{ copy().evidence }}</h3>
          <table v-if="rows.length" class="evidence-plain">
            <thead><tr><th scope="col">{{ copy().measurement }}</th><th scope="col">{{ copy().now }}</th><th scope="col">{{ copy().usual }}</th><th scope="col">{{ copy().change }}</th></tr></thead>
            <tbody><tr v-for="row in rows" :key="row.key"><th scope="row">{{ row.label }}</th><td>{{ row.now }}</td><td>{{ row.normal }}</td><td :class="{ 'is-up': row.rising }">{{ row.change }}</td></tr></tbody>
          </table>
          <p v-else class="dash-note">{{ copy().noMeasurements }}</p>
          <details class="incident-record">
            <summary>{{ copy().record }}</summary>
            <p class="dash-note">{{ copy().recordNote }}</p>
            <EvidenceTable v-if="selected.context.decisions.length" :decisions="selected.context.decisions" />
            <h4>{{ copy().timeline }}</h4>
            <ol class="incident-timeline"><li v-for="entry in entries" :key="entry.key" :class="{ 'is-release': entry.release }"><strong>{{ entry.title }}</strong> · {{ when(entry.at) }}<template v-if="entry.detail"> · {{ entry.detail }}</template></li></ol>
            <h4>{{ copy().related }}</h4>
            <p class="incident-availability"><span v-for="(available, source) in selected.context.availability" :key="source">{{ availabilityName[source] }}: {{ available ? copy().yes : copy().no }}</span></p>
            <ul v-if="selected.context.technical_evidence.length" class="incident-evidence">
              <li v-for="item in selected.context.technical_evidence" :id="item.evidence_id" :key="item.evidence_id">
                <strong>{{ item.service }} · {{ item.kind === 'span' ? copy().spanKind : copy().log }}</strong> · {{ when(item.observed_at) }}
                <small v-if="copy().codes[item.event_code] || item.duration_ms !== null">{{ copy().codes[item.event_code] ?? '' }}<template v-if="item.duration_ms !== null">{{ copy().codes[item.event_code] ? ' · ' : '' }}{{ item.duration_ms.toLocaleString(intlLocale(), { maximumFractionDigits: 1 }) }} ms</template></small>
                <small v-if="item.trace_id"><button class="incident-trace-button" type="button" :disabled="traceLoading" @click="emit('inspectTrace', item.trace_id, item.observed_at)">{{ copy().searchAll }}</button></small>
              </li>
            </ul>
            <LoadingSkeleton v-if="traceLoading" variant="records" :lines="3" :label="copy().searching" />
            <p v-if="traceError" role="alert">{{ copy().traceError(traceError) }}</p>
            <ol v-if="traceDetail" class="incident-evidence"><li v-for="event in traceDetail.events" :key="event.evidence_id"><strong>{{ event.service }}</strong> · {{ when(event.observed_at) }}<template v-if="event.duration_ms !== null"> · {{ event.duration_ms.toLocaleString(intlLocale(), { maximumFractionDigits: 1 }) }} ms</template></li></ol>
          </details>
        </section>

        <section class="incident-block dash-rise" style="--rise-delay: 280ms" aria-labelledby="affected-title">
          <h3 id="affected-title">{{ copy().affected }}</h3>
          <RouterLink v-for="service in selected.services" :key="service" class="affected-row" :to="{ name: 'service', params: { name: service } }">
            <strong>{{ service }}</strong><span>{{ serviceRole(service) ?? '' }}</span><span class="dash-arrow" aria-hidden="true">→</span>
          </RouterLink>
        </section>

        <div v-if="selected.status !== 'resolved' && canChangeStatus !== false" class="incident-actions">
          <button v-if="selected.status === 'open'" type="button" class="dash-btn dash-btn--quiet" :disabled="busy || statusHeld" @click="emit('changeStatus', 'investigating')">{{ statusHeld ? copy().taking : copy().take }}</button>
          <button type="button" class="dash-btn" :disabled="busy" @click="confirmResolve = true">{{ copy().resolve }}</button>
        </div>

        <ConfirmDialog :open="confirmResolve" :title="copy().closeTitle" :confirm-label="copy().closeConfirm" @confirm="resolveConfirmed" @cancel="confirmResolve = false">
          {{ copy().closeBody }}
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
.incident-stack { display: grid; overflow: hidden; border: 1px solid var(--color-line); border-radius: 14px; background: var(--color-card); }
.incident-older { margin-top: 4px; }
.incident-older summary { padding: 10px 4px; color: var(--color-muted); font-size: 14px; font-weight: 600; cursor: pointer; }
@media (hover: hover) { .incident-older summary:hover { color: var(--color-ink); } }
.incident-older-list { margin-top: 4px; }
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
.finding-outdated { margin: 0; padding: 8px 12px; border-radius: 8px; background: color-mix(in srgb, var(--color-warn) 14%, transparent); color: var(--color-warn-ink); font-size: 14px; line-height: 1.5; }
.finding-suggestion { display: grid; gap: 14px; padding-top: 20px; border-top: 1px solid var(--color-band-line); }
.finding-suggestion-head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.finding-suggestion-head h3 { margin: 0; font-size: 15px; font-weight: 650; }
.finding-thinking { margin: 0; color: #cfe2f6; font-size: 15px; animation: dash-pulse .9s ease-in-out infinite alternate; }
.finding-more summary { color: #cfe2f6; font-size: 14px; font-weight: 600; cursor: pointer; transition: color 170ms ease; }
@media (hover: hover) { .finding-more summary:hover { color: #ffffff; } }
.finding-more ul { margin: 8px 0 0; padding-left: 20px; color: var(--color-band-muted); line-height: 1.55; }
.finding-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.dash-btn--ghost { min-height: 40px; border: 1px solid rgba(255, 255, 255, .28); background: transparent; color: #fff; }
@media (hover: hover) { .dash-btn--ghost:hover:not(:disabled) { background: rgba(255, 255, 255, .1); } }
.incident-block { display: grid; gap: 12px; }
.incident-block h3 { margin: 0; color: var(--color-heading); font-size: 17px; font-weight: 650; }
.evidence-plain { width: 100%; border-collapse: collapse; overflow: hidden; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-card); font-size: 14px; }
.evidence-plain th, .evidence-plain td { padding: 12px 16px; border-bottom: 1px solid var(--color-line); text-align: left; }
.evidence-plain thead th { color: var(--color-muted); font-size: 12px; font-weight: 600; }
.evidence-plain tbody th { font-weight: 600; }
.evidence-plain tr:last-child > * { border-bottom: 0; }
.evidence-plain .is-up { color: var(--color-warn-ink); font-weight: 700; }
.incident-record { padding: 14px 16px; border: 1px solid var(--color-line); border-radius: 12px; background: var(--color-surface-alt); }
.incident-record summary { color: var(--color-link); font-weight: 650; cursor: pointer; transition: color 170ms ease; }
@media (hover: hover) { .incident-record summary:hover { color: var(--color-primary-hover); } }
.incident-record[open] summary { margin-bottom: 10px; }
.incident-record h4 { margin: 16px 0 6px; font-size: 14px; }
.incident-timeline, .incident-evidence { margin: 0; padding-left: 20px; line-height: 1.55; font-size: 14px; }
.incident-timeline .is-release { color: var(--color-muted); }
.incident-timeline .is-release strong { color: var(--color-link); font-weight: 600; }
.incident-evidence small { display: block; color: var(--color-muted); }
.incident-availability { display: flex; flex-wrap: wrap; gap: 12px; margin: 0; color: var(--color-muted); font-size: 13px; }
.incident-trace-button { border: 0; background: none; color: var(--color-link); font: inherit; text-decoration: underline; cursor: pointer; }
.affected-row { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 14px; padding: 12px 6px; border-bottom: 1px solid var(--color-line); color: var(--color-ink); text-decoration: none; transition: padding 190ms ease, background-color 170ms ease; }
@media (hover: hover) { .affected-row:hover { padding-left: 12px; background: var(--color-surface-alt); } }
.affected-row span { color: var(--color-muted); font-size: 14px; }
@media (hover: hover) { .affected-row:hover .dash-arrow { transform: translateX(4px); } }
.incident-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 10px; }
@keyframes meter-fill { from { transform: scaleX(0); transform-origin: left; } }
@media (max-width: 1180px) { .incidents { grid-template-columns: 1fr; } .incident-list { position: static; } }
@media (max-width: 560px) { .finding { padding: 20px; } .finding-top { flex-direction: column; } }
</style>
