<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import SelectMenu from "../components/shared/SelectMenu.vue";
import { defineCopy, intlLocale } from "../i18n";
import { useSessionStore } from "../stores/session";
import { useToastStore } from "../stores/toast";
import { useWorkspaceStore } from "../stores/workspace";
import { describeAuditEntry, teamMessage } from "../workspace/team";
import { exportAudit, getAuditPage, setAuditRetention } from "../workspace/service";
import type { AuditEntry } from "../workspace/types";
import { TelemetryApiError } from "../telemetry/types";

const words = defineCopy({
  tr: {
    intro: "Bu projede kimin neyi ne zaman değiştirdiği. Kayıtlar değiştirilemez.",
    filter: "Göster", filters: { "": "Hepsi", "incident.": "Olaylar", "key.": "Anahtarlar", "member.": "Ekip", "workspace.": "Proje" } as Record<string, string>,
    empty: "Bu seçimde kayıt yok.", more: "Daha eski kayıtlar", loading: "Yükleniyor", failed: "Geçmiş yüklenemedi. Sayfayı yenileyin.",
    keep: "Saklama süresi", keepNote: "Bu süreden eski kayıtlar her gün silinir. 90 gün ile 7 yıl arasında seçin.",
    days: "gün", save: "Kaydet", saved: "Saklama süresi güncellendi.",
    exportTitle: "Dışa aktar", exportNote: "Son bir yılın kayıtlarını bir dosya olarak indirin.",
    exportEnterprise: "Dışa aktarma Enterprise planında kullanılabilir.",
  },
  en: {
    intro: "Who changed what in this project, and when. Entries can't be edited.",
    filter: "Show", filters: { "": "All", "incident.": "Incidents", "key.": "Keys", "member.": "Team", "workspace.": "Project" } as Record<string, string>,
    empty: "No entries for this choice.", more: "Older entries", loading: "Loading", failed: "Couldn't load the history. Refresh the page.",
    keep: "Keep entries for", keepNote: "Entries older than this are deleted every day. Choose between 90 days and 7 years.",
    days: "days", save: "Save", saved: "Retention updated.",
    exportTitle: "Export", exportNote: "Download the last year's entries as a file.",
    exportEnterprise: "Export is available on the Enterprise plan.",
  },
});

const session = useSessionStore();
const workspace = useWorkspaceStore();
const toasts = useToastStore();
const entries = ref<AuditEntry[]>([]);
const page = ref(1);
const hasNext = ref(false);
const loading = ref(true);
const failed = ref(false);
const action = ref("");
const retention = ref(workspace.current?.audit_retention_days ?? 365);
const saving = ref(false);

const filterOptions = computed(() => Object.entries(words().filters).map(([value, label]) => ({ value, label })));
watch(action, () => load());
const canExport = computed(() => workspace.can("audit.export"));
const exportAllowed = computed(() => workspace.isSuperuser || workspace.current?.plan === "enterprise");

function when(value: string) {
  return new Intl.DateTimeFormat(intlLocale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

async function load(reset = true) {
  if (reset) {
    page.value = 1;
    entries.value = [];
  }
  loading.value = true;
  try {
    const result = await session.withFreshAccess((token) => getAuditPage(token, { page: page.value, action: action.value || undefined }));
    entries.value = reset ? result.results : [...entries.value, ...result.results];
    hasNext.value = result.has_next;
    failed.value = false;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}

function more() {
  page.value += 1;
  void load(false);
}

async function saveRetention() {
  saving.value = true;
  try {
    const result = await session.withFreshAccess((token) => setAuditRetention(token, Math.round(retention.value)));
    workspace.current = result;
    toasts.success(words().saved);
    void load();
  } catch (error) {
    toasts.error(teamMessage(error instanceof TelemetryApiError ? error.code : "failed"));
  } finally {
    saving.value = false;
  }
}

async function download(fileFormat: "csv" | "jsonl") {
  const end = new Date();
  const start = new Date(end.getTime() - 365 * 24 * 3600 * 1000);
  try {
    const blob = await session.withFreshAccess((token) => exportAudit(token, start.toISOString(), end.toISOString(), fileFormat));
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `audit-${workspace.current?.slug ?? "project"}.${fileFormat}`;
    link.click();
    URL.revokeObjectURL(link.href);
  } catch (error) {
    toasts.error(teamMessage(error instanceof TelemetryApiError ? error.code : "failed"));
  }
}

onMounted(() => load());
</script>

<template>
  <p class="history-intro">{{ words().intro }}</p>
  <div class="history-grid">
    <section class="history-card dash-rise" aria-labelledby="history-title">
      <div class="dash-section-head">
        <h2 id="history-title">{{ words().filter }}</h2>
        <div class="history-filter">
          <SelectMenu v-model="action" :options="filterOptions" labelledby="history-title" />
        </div>
      </div>
      <p v-if="failed" class="history-error" role="alert">{{ words().failed }}</p>
      <LoadingSkeleton v-else-if="loading && !entries.length" variant="records" :lines="5" />
      <ol v-else-if="entries.length" class="history-list">
        <li v-for="entry in entries" :key="entry.id">
          <time :datetime="entry.occurred_at">{{ when(entry.occurred_at) }}</time>
          <span>{{ describeAuditEntry(entry) }}</span>
        </li>
      </ol>
      <p v-else class="history-note">{{ words().empty }}</p>
      <button v-if="hasNext" type="button" class="dash-btn dash-btn--quiet" :disabled="loading" @click="more">{{ loading ? words().loading : words().more }}</button>
    </section>

    <aside v-if="workspace.can('audit.set_retention') || canExport" class="history-side">
      <section v-if="workspace.can('audit.set_retention')" class="history-card dash-rise" style="--rise-delay: 80ms" aria-labelledby="keep-title">
        <h2 id="keep-title">{{ words().keep }}</h2>
        <p class="history-note">{{ words().keepNote }}</p>
        <form class="history-keep" @submit.prevent="saveRetention">
          <label><input v-model.number="retention" type="number" min="90" max="2555" step="1" required :aria-label="words().keep" /> {{ words().days }}</label>
          <button type="submit" class="dash-btn" :disabled="saving">{{ words().save }}</button>
        </form>
      </section>
      <section v-if="canExport" class="history-card dash-rise" style="--rise-delay: 140ms" aria-labelledby="export-title">
        <h2 id="export-title">{{ words().exportTitle }}</h2>
        <template v-if="exportAllowed">
          <p class="history-note">{{ words().exportNote }}</p>
          <div class="history-export">
            <button type="button" class="dash-btn dash-btn--quiet" @click="download('csv')">CSV</button>
            <button type="button" class="dash-btn dash-btn--quiet" @click="download('jsonl')">JSON Lines</button>
          </div>
        </template>
        <p v-else class="history-note">{{ words().exportEnterprise }}</p>
      </section>
    </aside>
  </div>
</template>

<style scoped>
.history-intro { margin: 0 0 20px; color: var(--color-muted); font-size: 15px; line-height: 1.6; }
.history-grid { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr); gap: 20px; align-items: start; }
.history-side { display: grid; gap: 20px; }
.history-card { display: flex; flex-direction: column; gap: 14px; padding: 22px 24px; border: 1px solid var(--color-line); border-radius: 16px; background: var(--color-card); }
.history-card h2 { margin: 0; color: var(--color-heading); font-size: 17px; font-weight: 650; }
.history-filter { width: 11rem; }
.history-keep input { min-height: 38px; padding: 0 10px; border: 1px solid var(--color-control-line); border-radius: 10px; background: var(--color-control); color: var(--color-ink); font: inherit; font-size: 14px; }
.history-keep { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.history-keep input { width: 7rem; }
.history-keep label { color: var(--color-muted); font-size: 14px; }
.history-list { display: grid; margin: 0; padding: 0; border-top: 1px solid var(--color-line); list-style: none; }
.history-list li { display: grid; grid-template-columns: 11rem minmax(0, 1fr); gap: 12px; padding: 11px 2px; border-bottom: 1px solid var(--color-line); font-size: 14px; line-height: 1.5; }
.history-list time { color: var(--color-muted); font-size: 13px; }
.history-list span { color: var(--color-ink); overflow-wrap: anywhere; }
.history-export { display: flex; flex-wrap: wrap; gap: 10px; }
.history-note { margin: 0; color: var(--color-muted); font-size: 14px; line-height: 1.6; }
.history-error { margin: 0; color: var(--color-danger); font-size: 14px; }
.history-card .dash-btn { align-self: flex-start; min-height: 40px; }
@media (max-width: 900px) { .history-grid { grid-template-columns: 1fr; } .history-list li { grid-template-columns: 1fr; gap: 2px; } }
</style>
