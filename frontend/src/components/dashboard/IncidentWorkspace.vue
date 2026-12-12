<script setup lang="ts">
import { atClock } from "../../telemetry/clock-suffix";
import { defineCopy, intlLocale } from "../../i18n";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

import { incidentStory } from "../../incidents/incident-story";
import { incidentStatusTone, severityTone } from "../../incidents/status-tone";
import StatusPill from "./StatusPill.vue";
import { incidentReleases, releaseSentence, timelineEntries } from "../../incidents/incident-timeline";
import { isProviderRetrying } from "../../incidents/retry";
import { incidentSuggestion } from "../../incidents/suggestion";
import { detectedAt, detectorsAgree, deviationLevel, evidenceRows, filterIncidents, incidentShortTitle, otherReadings, severityReason, incidentTabs, splitByAge, startingTab, statusLabel, type IncidentTab } from "../../incidents/sentinel-finding";
import type { IncidentDetail, IncidentSummary, TraceDetailResponse } from "../../incidents/types";
import { serviceRole } from "../../telemetry/service-view";
import LoadingSkeleton from "../shared/LoadingSkeleton.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import EvidenceTable from "./EvidenceTable.vue";
import IncidentDifference from "./IncidentDifference.vue";
import IncidentMetricPanel from "./IncidentMetricPanel.vue";
import SimilarIncidents from "./SimilarIncidents.vue";
import IncidentRow from "./IncidentRow.vue";
import SegmentedTabs from "./SegmentedTabs.vue";
import SelectMenu from "../shared/SelectMenu.vue";
import { applyFilters, bulkTargets, incidentServices, NO_FILTERS, viewFilter, type IncidentFilters } from "../../incidents/list-tools";
import SavedViewBar from "./SavedViewBar.vue";
import { usePeopleStore } from "../../stores/people";
import { useRoute } from "vue-router";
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
  bulkStatus: [ids: string[], status: "investigating" | "resolved"];
  setOwner: [owner: "me" | number | null];
  close: [];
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
// Filter bar (service, severity) narrows the list before the status tabs count it (AC11).
const filters = ref<IncidentFilters>({ ...NO_FILTERS });
const people = usePeopleStore();
const myId = computed(() => people.profile?.id ?? null);
const filtered = computed(() => applyFilters(props.incidents, filters.value, myId.value));
const ownerOptions = computed(() => [
  { value: "any" as const, label: copy().ownerAny },
  { value: "me" as const, label: copy().ownerMe },
  { value: "none" as const, label: copy().ownerNone },
]);
const currentView = computed(() => viewFilter(filters.value, tab.value));
// A saved view in the address (?gorunum=) sets the filters and the tab (spec dashboard-saved-views-and-ownership).
const route = useRoute();
watch(() => [route.query.gorunum, people.views] as const, ([id]) => {
  const view = people.views.find((item) => item.id === id);
  if (!view) return;
  filters.value = { service: view.filter.service, severity: view.filter.severity, owner: view.filter.owner };
  tabPicked.value = true;
  tab.value = view.filter.tab;
}, { immediate: true });

// After a view is deleted the list goes back to the plain starting state, not the deleted view's filters.
function clearFilters() {
  filters.value = { ...NO_FILTERS };
  tabPicked.value = false;
  if (props.incidents.length) tab.value = startingTab(props.incidents, props.selected?.id ?? null);
}

// Owner of the selected incident; candidates load once for people who may assign.
const isMine = computed(() => Boolean(props.selected?.owner && props.selected.owner.id === myId.value));
const assignOptions = computed(() => [
  { value: "", label: copy().nobody },
  ...people.candidates.map((item) => ({ value: String(item.id), label: item.is_self ? copy().meName(item.name) : item.name })),
]);
watch(() => props.canChangeStatus, (can) => { if (can !== false && !people.candidates.length) void people.loadCandidates(); }, { immediate: true });
function assign(value: string) { emit("setOwner", value ? Number(value) : null); }
const serviceOptions = computed(() => [{ value: "*", label: copy().allServices }, ...incidentServices(props.incidents).map((name) => ({ value: name, label: name }))]);
const severityOptions = computed(() => [
  { value: "all" as const, label: copy().allSeverities },
  { value: "critical" as const, label: copy().critical },
  { value: "warning" as const, label: copy().warning },
]);
const filtering = computed(() => filters.value.service !== "*" || filters.value.severity !== "all");
const tabs = computed(() => incidentTabs().map((item) => ({ ...item, count: filterIncidents(filtered.value, item.value).length })));
const visible = computed(() => filterIncidents(filtered.value, tab.value));
const groups = computed(() => splitByAge(visible.value));
const olderOpen = ref(false);

// Bulk actions: checked rows, kept to the rows still in the list.
const canBulk = computed(() => props.canChangeStatus !== false);
const checked = ref(new Set<string>());
// Checkboxes appear only after "Select" (spec dashboard-landing-language AC4).
const selecting = ref(false);
function stopSelecting() {
  selecting.value = false;
  checked.value = new Set();
}
watch(() => props.incidents, (list) => { checked.value = new Set([...checked.value].filter((id) => list.some((item) => item.id === id))); });
function toggle(id: string) { const next = new Set(checked.value); if (next.has(id)) next.delete(id); else next.add(id); checked.value = next; }
const allChecked = computed(() => visible.value.length > 0 && visible.value.every((item) => checked.value.has(item.id)));
function toggleAll() { checked.value = allChecked.value ? new Set() : new Set(visible.value.map((item) => item.id)); }
const takeTargets = computed(() => bulkTargets(props.incidents, checked.value, "investigating"));
const resolveTargets = computed(() => bulkTargets(props.incidents, checked.value, "resolved"));
const confirmBulk = ref(false);
function bulk(status: "investigating" | "resolved") {
  const ids = (status === "investigating" ? takeTargets.value : resolveTargets.value).map((item) => item.id);
  confirmBulk.value = false;
  if (!ids.length) return;
  checked.value = new Set();
  emit("bulkStatus", ids, status);
}

// Below the two-column width the detail opens as a side panel over the list (AC10).
const narrowQuery = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(max-width: 1180px)") : null;
const narrow = ref(Boolean(narrowQuery?.matches));
const onNarrow = (event: MediaQueryListEvent) => { narrow.value = event.matches; };
const detail = ref<HTMLElement | null>(null);
const panelWanted = computed(() => narrow.value && Boolean(props.selected || props.detailLoading || props.missing));
let returnTo = "";
watch([panelWanted, detail], ([wanted, element]) => {
  if (!(element instanceof HTMLDialogElement)) return;
  if (wanted && !element.open) element.showModal();
  if (!wanted && element.open) {
    element.close();
    // Focus goes back to the row the panel was opened for, once the list is no longer inert.
    if (returnTo) document.querySelector<HTMLElement>(`[data-incident="${returnTo}"]`)?.focus();
    returnTo = "";
  }
}, { flush: "post" });
function closePanel() {
  returnTo = props.selected?.id ?? "";
  emit("close");
}

// j / k move through the visible list (the layout sends "dash:list-step").
function step(event: Event) {
  const order = [...groups.value.recent, ...groups.value.older];
  if (!order.length) return;
  const at = order.findIndex((item) => item.id === props.selected?.id);
  const next = order[Math.min(order.length - 1, Math.max(0, at < 0 ? 0 : at + (event as CustomEvent<number>).detail))];
  if (!next || next.id === props.selected?.id) return;
  if (groups.value.older.includes(next)) olderOpen.value = true;
  emit("inspect", next.id);
  void nextTick(() => document.querySelector<HTMLElement>(`[data-incident="${next.id}"]`)?.focus());
}
onMounted(() => { narrowQuery?.addEventListener("change", onNarrow); window.addEventListener("dash:list-step", step); });
onBeforeUnmount(() => { narrowQuery?.removeEventListener("change", onNarrow); window.removeEventListener("dash:list-step", step); });
watch(() => [props.selected?.id, groups.value.older.length] as const, ([id]) => {
  if (id && groups.value.older.some((item) => item.id === id)) olderOpen.value = true;
}, { immediate: true });

const story = computed(() => (props.selected ? incidentStory(props.selected).join(" ") : ""));
const level = computed(() => deviationLevel(props.selected?.anomalies.map((item) => item.severity) ?? []));
const agree = computed(() => (props.selected ? detectorsAgree(props.selected.anomalies) : false));
const rows = computed(() => (props.selected ? evidenceRows(props.selected) : []));
const reason = computed(() => (props.selected ? severityReason(props.selected.severity, rows.value[0] ?? null) : ""));
const others = computed(() => (props.selected ? otherReadings(props.selected, rows.value.map((row) => row.key)) : []));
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
  // The same title as the list row, so one incident never reads two ways (spec incident-signal-consistency).
  return incidentShortTitle(incident);
});
const finding = computed(() => result.value?.probable_root_cause ?? copy().defaultFinding(props.selected?.root_service ?? ""));
const entries = computed(() => (props.selected ? timelineEntries(props.selected) : []));
const releases = computed(() => (props.selected ? incidentReleases(props.selected) : []));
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
    defaultFinding: (service: string) => `${service} servisinin ölçümleri normal davranışından ayrıldı.`,
    availability: { metrics: "Ölçümler", logs: "Günlük kayıtları", traces: "İstek izleri", deployments: "Sürüm değişiklikleri" } as Record<string, string>,
    list: "Olay listesi", statusTabs: "Olay durumu",
    filters: "Olay filtreleri", serviceFilter: "Servis", allServices: "Tüm servisler", severityFilter: "Önem", allSeverities: "Tümü",
    clearFilters: "Filtreleri temizle", noMatch: "Bu filtrelerle eşleşen olay yok.",
    select: "Seç", doneSelecting: "Bitti", selectAll: "Görünenleri seç", bulk: "Toplu işlem", picked: (count: number) => `${count} olay seçildi`,
    bulkTake: (count: number) => `İncelemeye al (${count})`, bulkResolve: (count: number) => `Çözüldü olarak işaretle (${count})`, clearPicked: "Seçimi temizle",
    bulkTitle: (count: number) => `${count} olay kapatılsın mı?`, bulkConfirm: "Evet, kapat", bulkNote: "Sorun yeniden görülürse Sentinel yeni bir olay açar.",
    closePanel: "Olayı kapat ve listeye dön",
    ownerFilter: "Sahibi", ownerAny: "Herkesin olayları", ownerMe: "Bana atananlar", ownerNone: "Sahibi olmayanlar",
    owner: "Sahibi", nobody: "Henüz kimse almadı", meName: (name: string) => `${name} (siz)`, assignMe: "Bana ata", takeMine: "Bana ata ve incelemeye al",
    emptyTab: "Bu sekmede olay yok.", emptyTitle: "Son 24 saatte olay yok", emptyAction: "Bir deney başlat",
    empty: "Sentinel bir sapma yakalarsa burada görürsünüz. Nasıl göründüğünü merak ediyorsanız demo ortamında bir deney başlatabilirsiniz.",
    emptyRecent: "Son 24 saatte bu sekmede olay yok.",
    older: (count: number) => `Daha eski olaylar (${count})`,
    loadingIncident: "Olay yükleniyor", loadingMetrics: "Olay ölçümleri yükleniyor", loadingEvidence: "Olay kanıtları yükleniyor",
    pick: "Ayrıntıyı görmek için listeden bir olay seçin.",
    critical: "Kritik", warning: "Uyarı",
    findingTitle: "Bulgu", stepDeviation: "Sapma", stepIncident: "Olay", stepFirst: "İlk adım", detected: "Tespit", level: "Sapma düzeyi",
    how: "Bu dakika, servisin normal davranışından belirgin biçimde farklıydı.",
    agree: "Sentinel iki ayrı yoldan baktı, ikisi de aynı dakikayı gösterdi.",
    next: "Önerilen kontroller", noSteps: "Önce bu servisin olaydaki ölçümlerine bakın.",
    basedOn: (count: number) => `${count} kanıta dayanıyor`,
    alternatives: "Başka olası nedenler",
    slow: "Bu biraz uzun sürdü. Birazdan yeniden bakın.", retrying: "Sentinel birazdan yeniden deneyecek.", looking: "Sentinel olaya bakıyor…",
    reviewing: "Sentinel inceliyor",
    failed: "Şu an hazırlanamadı.", notEnabled: "Bu özellik henüz açık değil.", tryLater: "Biraz sonra yeniden deneyin.",
    outdated: "Bu öneri yazıldıktan sonra olay büyüdü. Güncel bulgularla yeniden inceletin.",
    refresh: "Durumu yenile", again: "Yeniden incele", retry: "Tekrar dene", ask: "Sentinel incelesin",
    evidence: "Kanıtlar", measurement: "Ölçüm", now: "Şimdi", usual: "Normalde", change: "Değişim",
    noMeasurements: "Bu olay için saklanan ölçüm yok.",
    others: "Normalinden sapmayan ya da karşılaştıracak geçmişi olmayan diğer ölçümler",
    record: "Karar kaydı", recordNote: "Uyarının dayandığı ölçümler burada saklanır. Neden uyarı verildiğine istediğiniz zaman bakabilirsiniz.",
    happened: "Ne oldu", releases: "Olay çevresindeki sürümler", related: "İlgili kayıtlar", yes: "var", no: "yok",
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
    defaultFinding: (service: string) => `${service}'s measurements moved away from its usual behavior.`,
    availability: { metrics: "Measurements", logs: "Logs", traces: "Traces", deployments: "Releases" },
    list: "Incident list", statusTabs: "Incident status",
    filters: "Incident filters", serviceFilter: "Service", allServices: "All services", severityFilter: "Severity", allSeverities: "All",
    clearFilters: "Clear filters", noMatch: "No incidents match these filters.",
    select: "Select", doneSelecting: "Done", selectAll: "Select shown", bulk: "Bulk actions", picked: (count: number) => `${count} selected`,
    bulkTake: (count: number) => `Move to investigating (${count})`, bulkResolve: (count: number) => `Mark as resolved (${count})`, clearPicked: "Clear selection",
    bulkTitle: (count: number) => `Close ${count} incidents?`, bulkConfirm: "Yes, close them", bulkNote: "If the problem comes back, Sentinel will open a new incident.",
    closePanel: "Close the incident and go back to the list",
    ownerFilter: "Owner", ownerAny: "Everyone's incidents", ownerMe: "Assigned to me", ownerNone: "No owner",
    owner: "Owner", nobody: "Nobody has taken it yet", meName: (name: string) => `${name} (you)`, assignMe: "Assign to me", takeMine: "Assign to me and investigate",
    emptyTab: "No incidents in this tab.", emptyTitle: "No incidents in the last 24 hours", emptyAction: "Start an experiment",
    empty: "If Sentinel catches a deviation, you'll see it here. To see what one looks like, start an experiment in the demo environment.",
    emptyRecent: "No incidents in this tab in the last 24 hours.",
    older: (count: number) => `Older incidents (${count})`,
    loadingIncident: "Loading incident", loadingMetrics: "Loading incident measurements", loadingEvidence: "Loading incident evidence",
    pick: "Pick an incident from the list to see the details.",
    critical: "Critical", warning: "Warning",
    findingTitle: "Finding", stepDeviation: "Deviation", stepIncident: "Incident", stepFirst: "First step", detected: "Detected", level: "Deviation level",
    how: "This minute was clearly different from the service's usual behavior.",
    agree: "Sentinel looked at it two different ways, and both pointed to the same minute.",
    next: "Suggested checks", noSteps: "Start with this service's measurements in the incident.",
    basedOn: (count: number) => (count === 1 ? "Based on 1 piece of evidence" : `Based on ${count} pieces of evidence`),
    alternatives: "Other possible causes",
    slow: "This is taking a while. Check back shortly.", retrying: "Sentinel will try again shortly.", looking: "Sentinel is looking into it…",
    reviewing: "Sentinel is reviewing",
    failed: "Couldn't prepare it right now.", notEnabled: "This feature isn't turned on yet.", tryLater: "Try again in a moment.",
    outdated: "The incident grew after this suggestion was written. Ask for a new review with the current findings.",
    refresh: "Refresh status", again: "Review again", retry: "Try again", ask: "Ask Sentinel to review",
    evidence: "Evidence", measurement: "Measurement", now: "Now", usual: "Usually", change: "Change",
    noMeasurements: "No stored measurements for this incident.",
    others: "Other readings that stayed normal or have no history to compare with",
    record: "Decision record", recordNote: "The measurements behind this alert are kept here, so you can check at any time why it was raised.",
    happened: "What happened", releases: "Releases around the incident", related: "Related records", yes: "available", no: "none",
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
      <div v-if="incidents.length" class="incident-filters" role="group" :aria-label="copy().filters">
        <span id="incident-service-label" class="sr-only">{{ copy().serviceFilter }}</span>
        <SelectMenu v-model="filters.service" :options="serviceOptions" labelledby="incident-service-label" />
        <SegmentedTabs v-model="filters.severity" :options="severityOptions" :label="copy().severityFilter" />
        <span id="incident-owner-label" class="sr-only">{{ copy().ownerFilter }}</span>
        <SelectMenu v-model="filters.owner" :options="ownerOptions" labelledby="incident-owner-label" />
        <SavedViewBar :filter="currentView" @removed="clearFilters" />
      </div>
      <SegmentedTabs :model-value="tab" :options="tabs" :label="copy().statusTabs" @update:model-value="pickTab" />
      <div v-if="canBulk && visible.length" class="incident-bulk" :class="{ 'is-active': checked.size }" role="group" :aria-label="copy().bulk">
        <button v-if="!selecting" type="button" class="dash-btn dash-btn--ghost dash-btn--sm incident-select" @click="selecting = true">{{ copy().select }}</button>
        <template v-else>
        <label class="incident-all"><input type="checkbox" :checked="allChecked" :indeterminate.prop="checked.size > 0 && !allChecked" @change="toggleAll" />{{ checked.size ? copy().picked(checked.size) : copy().selectAll }}</label>
        <template v-if="checked.size">
          <button type="button" class="dash-btn dash-btn--secondary dash-btn--sm" :disabled="busy || !takeTargets.length" @click="bulk('investigating')">{{ copy().bulkTake(takeTargets.length) }}</button>
          <button type="button" class="dash-btn dash-btn--sm" :disabled="busy || !resolveTargets.length" @click="confirmBulk = true">{{ copy().bulkResolve(resolveTargets.length) }}</button>
          <button type="button" class="dash-btn dash-btn--ghost dash-btn--sm" @click="checked = new Set()">{{ copy().clearPicked }}</button>
        </template>
        <button type="button" class="dash-btn dash-btn--ghost dash-btn--sm" @click="stopSelecting">{{ copy().doneSelecting }}</button>
        </template>
      </div>
      <ConfirmDialog :open="confirmBulk" :title="copy().bulkTitle(resolveTargets.length)" :confirm-label="copy().bulkConfirm" @confirm="bulk('resolved')" @cancel="confirmBulk = false">
        <p>{{ copy().bulkNote }}</p>
      </ConfirmDialog>
      <p v-if="!visible.length && filtering" class="dash-note incident-empty">{{ copy().noMatch }} <button type="button" class="dash-link" @click="filters = { ...NO_FILTERS }">{{ copy().clearFilters }}</button></p>
      <p v-else-if="!visible.length && incidents.length" class="dash-note incident-empty">{{ copy().emptyTab }}</p>
      <div v-else-if="!visible.length" class="dash-empty">
        <p><strong>{{ copy().emptyTitle }}</strong></p>
        <p>{{ copy().empty }}</p>
        <RouterLink class="dash-btn dash-btn--secondary dash-btn--sm" :to="{ name: 'experiments' }">{{ copy().emptyAction }}</RouterLink>
      </div>
      <p v-if="visible.length && !groups.recent.length" class="dash-note incident-empty">{{ copy().emptyRecent }}</p>
      <div v-if="groups.recent.length" class="incident-stack">
        <IncidentRow v-for="(incident, index) in groups.recent" :key="incident.id" :incident="incident" :selected="selected?.id === incident.id" :when="when(incident.started_at)" :delay="Math.min(index, 8) * 40" :checkable="canBulk && selecting" :checked="checked.has(incident.id)" @toggle="toggle" @inspect="emit('inspect', $event)" />
      </div>
      <details v-if="groups.older.length" class="incident-older" :open="olderOpen" @toggle="olderOpen = ($event.target as HTMLDetailsElement).open">
        <summary>{{ copy().older(groups.older.length) }}</summary>
        <div class="incident-older-list incident-stack">
          <IncidentRow v-for="incident in groups.older" :key="incident.id" :incident="incident" :selected="selected?.id === incident.id" :when="when(incident.started_at)" :delay="0" :checkable="canBulk && selecting" :checked="checked.has(incident.id)" @toggle="toggle" @inspect="emit('inspect', $event)" />
        </div>
      </details>
    </section>

    <component :is="narrow ? 'dialog' : 'article'" ref="detail" class="incident-detail" :class="{ 'incident-panel': narrow }" :aria-label="narrow ? title || copy().list : undefined" @cancel.prevent="closePanel()">
      <div v-if="narrow" class="incident-panel-bar">
        <button type="button" class="dash-btn dash-btn--ghost dash-btn--sm" @click="closePanel()">
          <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M10 4L6 8l4 4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
          {{ copy().closePanel }}
        </button>
      </div>
      <div v-if="detailLoading" class="incident-detail-skeleton">
        <LoadingSkeleton variant="lines" :lines="3" :label="copy().loadingIncident" />
        <LoadingSkeleton variant="chart" :label="copy().loadingMetrics" />
        <LoadingSkeleton variant="records" :lines="3" :label="copy().loadingEvidence" />
      </div>
      <p v-else-if="missing" class="dash-notice dash-notice--error" role="alert">{{ missing }}</p>
      <p v-else-if="!selected" class="dash-note incident-empty">{{ copy().pick }}</p>
      <template v-else>
        <header class="incident-head">
          <div class="incident-head-top">
            <p class="incident-meta">
              <StatusPill :tone="severityTone(selected.severity)" :label="selected.severity === 'critical' ? copy().critical : copy().warning" />
              <StatusPill :tone="incidentStatusTone(selected.status)" :label="statusLabel(selected.status)" plain />
              <span>{{ timeline }}</span>
            </p>
            <div v-if="selected.status !== 'resolved' && canChangeStatus !== false" class="incident-actions">
              <button v-if="selected.status === 'open'" type="button" class="dash-btn dash-btn--secondary" :disabled="busy || statusHeld" @click="emit('changeStatus', 'investigating')">{{ statusHeld ? copy().taking : copy().take }}</button>
              <button type="button" class="dash-btn" :disabled="busy" @click="confirmResolve = true">{{ copy().resolve }}</button>
            </div>
          </div>
          <h2>{{ title }}</h2>
          <p v-if="reason" class="incident-reason">{{ reason }}</p>
        </header>
        <!-- Deviation, Incident, First step: the story the landing page tells (spec dashboard-landing-language AC5). -->
        <section class="incident-step incident-deviation" aria-labelledby="deviation-title">
          <h3 id="deviation-title">{{ copy().stepDeviation }}</h3>
              <p class="finding-say">{{ finding }}</p>
              <dl class="finding-facts">
                <div><dt>{{ copy().detected }}</dt><dd>{{ detectedAt(selected) }}</dd></div>
                <div>
                  <dt>{{ copy().level }}</dt>
                  <dd class="finding-level"><span class="finding-meter" :aria-label="`${level.step} / 3`"><i v-for="step in 3" :key="step" :class="{ on: step <= level.step }" /></span>{{ level.label }}</dd>
                </div>
              </dl>
              <p class="finding-how">{{ agree ? `${copy().how} ${copy().agree}` : copy().how }}</p>
        <IncidentMetricPanel :incident="selected" />
        <div v-if="releases.length" class="incident-sub incident-releases">
          <h4 class="incident-sub-title">{{ copy().releases }}</h4>
          <ul><li v-for="item in releases" :key="item.evidence_id">{{ releaseSentence(item) }}</li></ul>
        </div>
        <IncidentDifference :incident="selected" />

        <div class="incident-sub">
          <h4 class="incident-sub-title">{{ copy().evidence }}</h4>
          <table v-if="rows.length" class="dash-table evidence-plain">
            <thead><tr><th scope="col">{{ copy().measurement }}</th><th scope="col">{{ copy().now }}</th><th scope="col">{{ copy().usual }}</th><th scope="col">{{ copy().change }}</th></tr></thead>
            <tbody><tr v-for="row in rows" :key="row.key"><th scope="row">{{ row.label }}</th><td>{{ row.now }}</td><td>{{ row.normal }}</td><td :class="{ 'is-up': row.rising }">{{ row.change }}</td></tr></tbody>
          </table>
          <p v-else-if="!others.length" class="dash-note">{{ copy().noMeasurements }}</p>
          <p v-if="others.length" class="dash-note evidence-others">{{ copy().others }} {{ others.map((item) => `${item.label} ${item.now}`).join(" · ") }}</p>
          <details class="incident-record">
            <summary>{{ copy().record }}</summary>
            <p class="dash-note">{{ copy().recordNote }}</p>
            <EvidenceTable v-if="selected.context.decisions.length" :decisions="selected.context.decisions" />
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
        </div>

        </section>
        <section class="incident-step incident-group" aria-labelledby="group-title">
          <h3 id="group-title">{{ copy().stepIncident }}</h3>
          <div class="incident-owner">
            <span class="incident-owner-label" id="incident-owner-pick">{{ copy().owner }}</span>
            <template v-if="canChangeStatus !== false && selected.status !== 'resolved' && people.candidates.length">
              <SelectMenu :model-value="selected.owner ? String(selected.owner.id) : ''" :options="assignOptions" labelledby="incident-owner-pick" @update:model-value="assign" />
              <button v-if="!isMine" type="button" class="dash-btn dash-btn--secondary dash-btn--sm" :disabled="busy" @click="emit('setOwner', 'me')">{{ selected.status === "open" ? copy().takeMine : copy().assignMe }}</button>
            </template>
            <strong v-else>{{ selected.owner?.name ?? copy().nobody }}</strong>
          </div>
          <p class="dash-note">{{ story }}</p>
          <SpreadDiagram v-if="selected.services.length > 1 && dependencies.length" :incident="selected" :dependencies="dependencies" />
        <div class="incident-sub">
          <h4 class="incident-sub-title">{{ copy().affected }}</h4>
          <RouterLink v-for="service in selected.services" :key="service" class="affected-row" :to="{ name: 'service', params: { name: service } }">
            <strong>{{ service }}</strong><span>{{ serviceRole(service) ?? '' }}</span><span class="dash-arrow" aria-hidden="true">→</span>
          </RouterLink>
        </div>
        <div class="incident-sub">
          <h4 class="incident-sub-title">{{ copy().happened }}</h4>
          <ol class="incident-timeline"><li v-for="entry in entries" :key="entry.key" :class="{ 'is-release': entry.release }"><time :datetime="entry.at">{{ when(entry.at) }}</time><span>{{ entry.title }}<template v-if="entry.detail">, {{ entry.detail }}</template></span></li></ol>
        </div>
        <SimilarIncidents :incident="selected" />
        </section>
        <section class="incident-step finding" aria-labelledby="finding-title">
          <h3 id="finding-title">{{ copy().stepFirst }}</h3>
          <div class="finding-suggestion" aria-live="polite">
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
              <button v-if="suggestion.pending" type="button" class="dash-btn dash-btn--secondary dash-btn--sm" :disabled="busy" @click="emit('refreshDetail')">{{ copy().refresh }}</button>
              <button v-else type="button" class="dash-btn dash-btn--secondary dash-btn--sm" :disabled="busy || !selected.context.evidence_ids.length" @click="emit('analyze')">{{ analysis?.status === 'complete' ? copy().again : analysis?.status === 'failed' ? copy().retry : copy().ask }}</button>
            </div>
          </div>
        </section>


        <ConfirmDialog :open="confirmResolve" :title="copy().closeTitle" :confirm-label="copy().closeConfirm" @confirm="resolveConfirmed" @cancel="confirmResolve = false">
          {{ copy().closeBody }}
        </ConfirmDialog>
      </template>
    </component>
  </section>
</template>

<style scoped>
.incidents { display: grid; grid-template-columns: minmax(20rem, .8fr) minmax(0, 1.8fr); gap: 24px; align-items: start; }
.incident-list { position: sticky; top: 16px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; min-width: 0; }
.incident-list > .segmented { width: 100%; margin-bottom: 4px; overflow-x: auto; scrollbar-width: none; }
.incident-filters { display: flex; flex-wrap: wrap; gap: 8px; min-width: 0; }
.incident-filters > * { flex: 1 1 140px; min-width: 0; }
.incident-filters .segmented { flex: 0 0 auto; width: auto; margin: 0; }
.incident-owner { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; color: var(--color-muted); font-size: var(--text-sm); }
.incident-owner strong { color: var(--color-ink); font-weight: 500; }
.incident-owner-label { margin-right: 2px; }
.incident-bulk { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px; min-height: 30px; }
.incident-select { margin-left: auto; }
.incident-all { display: inline-flex; align-items: center; gap: 8px; margin-right: auto; color: var(--color-muted); font-size: var(--text-sm); cursor: pointer; }
.incident-bulk.is-active .incident-all { color: var(--select-ink); font-weight: 600; }
.incident-all input { width: 16px; height: 16px; margin: 0; accent-color: var(--select-mark); }
.dash-link { padding: 0; border: 0; background: none; color: var(--color-link); font: inherit; text-decoration: underline; cursor: pointer; }
.incident-panel { width: min(760px, 100vw); max-width: 100vw; height: 100vh; max-height: 100vh; margin: 0 0 0 auto; padding: 0 20px 32px; overflow-y: auto; border: 0; border-left: 1px solid var(--color-line); background: var(--color-surface); color: var(--color-ink); box-shadow: var(--shadow-float); }
.incident-panel[open] { display: grid; align-content: start; }
/* .incident-detail sets display: grid, which would show the closed dialog; keep it hidden until opened. */
.incident-panel:not([open]) { display: none; }
.incident-panel::backdrop { background: rgba(15, 23, 42, .35); }
.incident-panel-bar { position: sticky; top: 0; z-index: 2; margin: 0 -20px; padding: 10px 12px; border-bottom: 1px solid var(--color-line); background: var(--color-surface); }
.incident-panel-bar .dash-btn { gap: 6px; }
.incident-empty { padding: 12px 4px; }
/* Ruled rows, no box around the list. */
.incident-stack { display: grid; border-top: 1px solid var(--color-line-strong); border-bottom: 1px solid var(--color-line); }
.incident-older { margin-top: 4px; }
.incident-older summary { padding: 8px 4px; color: var(--color-muted); font-size: var(--text-base); font-weight: 600; cursor: pointer; }
@media (hover: hover) { .incident-older summary:hover { color: var(--color-ink); } }
.incident-older-list { margin-top: 4px; }
.incident-detail { display: grid; gap: 20px; min-width: 0; }
.incident-head { display: grid; gap: 10px; }
.incident-head-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.incident-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0; color: var(--color-muted); font-size: var(--text-sm); }
.incident-head h2 { margin: 0; color: var(--color-heading); font-size: var(--text-lg); font-weight: 600; letter-spacing: -.01em; }
.incident-actions { display: flex; flex-wrap: wrap; gap: 8px; }
/* Each step is a ruled section, no card inside a card (spec dashboard-landing-language AC3, AC5). */
.incident-step { display: grid; gap: 14px; min-width: 0; padding-top: 16px; border-top: 1px solid var(--color-line-strong); }
.incident-step > h3 { margin: 0; color: var(--color-heading); font-size: var(--text-lg); font-weight: 600; letter-spacing: -.02em; }
.incident-sub { display: grid; gap: 10px; }
.incident-sub-title { margin: 6px 0 0; color: var(--color-muted); font-size: var(--text-sm); font-weight: 500; }
.finding-say { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 500; line-height: 1.45; text-wrap: pretty; }
.finding-facts { display: flex; flex-wrap: wrap; gap: 12px 36px; margin: 0; }
.finding-facts dt { color: var(--color-muted); font-size: var(--text-xs); }
.finding-facts dd { margin: 4px 0 0; color: var(--color-heading); font-size: var(--text-base); font-weight: 600; }
.finding-level { display: flex; align-items: center; gap: 10px; }
.finding-meter { display: inline-flex; gap: 3px; }
.finding-meter i { width: 18px; height: 6px; border-radius: var(--radius-sm); background: var(--color-line); }
.finding-meter i.on { background: var(--tint-amber-mark); }
.finding-how { margin: 0; color: var(--color-muted); font-size: var(--text-base); line-height: 1.55; }
.finding-muted { margin: 0; color: var(--color-muted); font-size: var(--text-sm); line-height: 1.55; opacity: .85; }
.finding-outdated { margin: 0; padding: 8px 12px; border-radius: var(--radius-md); background: var(--tint-amber-bg); color: var(--tint-amber-ink); font-size: var(--text-base); line-height: 1.5; }
.finding-suggestion { display: grid; gap: 12px; }
.finding-thinking { margin: 0; color: var(--color-muted); font-size: var(--text-base); }
.finding-more summary { color: var(--color-link); font-size: var(--text-base); font-weight: 600; cursor: pointer; }
.finding-more ul { margin: 8px 0 0; padding-left: 20px; line-height: 1.55; }
.finding-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.evidence-plain .is-up { color: var(--tint-amber-ink); font-weight: 600; }
.incident-record { padding: 10px 0 0; border-top: 1px solid var(--color-line); }
.incident-record summary { color: var(--color-link); font-weight: 600; cursor: pointer; }
.incident-record[open] summary { margin-bottom: 10px; }
.incident-record h4 { margin: 16px 0 6px; font-size: var(--text-base); }
.incident-evidence { margin: 0; padding-left: 20px; font-size: var(--text-base); line-height: 1.55; }
/* Plain sentences with their time in a narrow column (spec incident-page-evidence AC7). */
.incident-timeline { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; font-size: var(--text-base); line-height: 1.5; }
.incident-timeline li { display: grid; grid-template-columns: minmax(84px, max-content) minmax(0, 1fr); gap: 14px; }
.incident-timeline time { color: var(--color-muted); font-family: var(--font-mono); font-size: var(--text-sm); }
.incident-timeline .is-release span { color: var(--color-muted); }
.incident-releases ul { margin: 0; padding-left: 18px; font-size: var(--text-base); line-height: 1.55; }
.incident-evidence small { display: block; color: var(--color-muted); }
.incident-availability { display: flex; flex-wrap: wrap; gap: 12px; margin: 0; color: var(--color-muted); font-size: var(--text-sm); }
.incident-trace-button { border: 0; background: none; color: var(--color-link); font: inherit; text-decoration: underline; cursor: pointer; }
.affected-row { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 14px; padding: 10px 8px; border-bottom: 1px solid var(--color-line); color: var(--color-ink); text-decoration: none; }
@media (hover: hover) { .affected-row:hover { background: var(--color-surface-alt); } }
.affected-row span { color: var(--color-muted); font-size: var(--text-base); }
@media (max-width: 1180px) { .incidents { grid-template-columns: 1fr; } .incident-list { position: static; } }
.incident-reason { margin: 4px 0 0; color: var(--color-muted); font-size: var(--text-sm); }
</style>
