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
    when: "Zaman", what: "Değişiklik",
    filter: "Göster", filters: { "": "Hepsi", "incident.": "Olaylar", "key.": "Anahtarlar", "member.": "Ekip", "workspace.": "Proje" } as Record<string, string>,
    empty: "Bu seçimde kayıt yok.", emptyAll: "Ayarlar, ekip ve olay durumu değiştikçe kim neyi ne zaman yaptı burada listelenir.", emptyFiltered: "Başka türde değişiklikler olabilir.", showAll: "Tüm kayıtları göster", more: "Daha eski kayıtlar", loading: "Yükleniyor", failed: "Geçmiş yüklenemedi. Sayfayı yenileyin.",
    keep: "Saklama süresi", keepNote: "Bu süreden eski kayıtlar her gün silinir. 90 gün ile 7 yıl arasında seçin.",
    days: "gün", save: "Kaydet", saved: "Saklama süresi güncellendi.",
    exportTitle: "Dışa aktar", exportNote: "Son bir yılın kayıtlarını bir dosya olarak indirin.",
    exportEnterprise: "Dışa aktarma Enterprise planında kullanılabilir.",
  },
  en: {
    when: "When", what: "Change",
    filter: "Show", filters: { "": "All", "incident.": "Incidents", "key.": "Keys", "member.": "Team", "workspace.": "Project" } as Record<string, string>,
    empty: "No entries for this choice.", emptyAll: "As settings, team and incident status change, who did what and when is listed here.", emptyFiltered: "There may be changes of another kind.", showAll: "Show all entries", more: "Older entries", loading: "Loading", failed: "Couldn't load the history. Refresh the page.",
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
  <div class="history-grid">
    <section class="history-main" aria-labelledby="history-title">
      <div class="history-toolbar">
        <span id="history-title" class="history-label">{{ words().filter }}</span>
        <div class="history-filter"><SelectMenu v-model="action" :options="filterOptions" labelledby="history-title" /></div>
      </div>
      <p v-if="failed" class="dash-notice dash-notice--error" role="alert">{{ words().failed }}</p>
      <LoadingSkeleton v-else-if="loading && !entries.length" variant="records" :lines="5" />
      <div v-else-if="entries.length" class="dash-panel history-table">
        <table class="dash-table">
          <thead><tr><th scope="col">{{ words().when }}</th><th scope="col">{{ words().what }}</th></tr></thead>
          <tbody>
            <tr v-for="entry in entries" :key="entry.id">
              <td class="history-time"><time :datetime="entry.occurred_at">{{ when(entry.occurred_at) }}</time></td>
              <td>{{ describeAuditEntry(entry) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="dash-empty">
        <p><strong>{{ words().empty }}</strong></p>
        <p>{{ !action ? words().emptyAll : words().emptyFiltered }}</p>
        <button v-if="action" type="button" class="dash-btn dash-btn--secondary dash-btn--sm" @click="action = ''">{{ words().showAll }}</button>
      </div>
      <button v-if="hasNext" type="button" class="dash-btn dash-btn--secondary history-more" :disabled="loading" @click="more">{{ loading ? words().loading : words().more }}</button>
    </section>

    <aside v-if="workspace.can('audit.set_retention') || canExport" class="history-side">
      <section v-if="workspace.can('audit.set_retention')" class="dash-panel history-card" aria-labelledby="keep-title">
        <h2 id="keep-title">{{ words().keep }}</h2>
        <p class="dash-note">{{ words().keepNote }}</p>
        <form class="history-keep" @submit.prevent="saveRetention">
          <label><input v-model.number="retention" type="number" min="90" max="2555" step="1" required :aria-label="words().keep" /> {{ words().days }}</label>
          <button type="submit" class="dash-btn dash-btn--sm" :disabled="saving">{{ words().save }}</button>
        </form>
      </section>
      <section v-if="canExport" class="dash-panel history-card" aria-labelledby="export-title">
        <h2 id="export-title">{{ words().exportTitle }}</h2>
        <template v-if="exportAllowed">
          <p class="dash-note">{{ words().exportNote }}</p>
          <div class="history-export">
            <button type="button" class="dash-btn dash-btn--secondary dash-btn--sm" @click="download('csv')">CSV</button>
            <button type="button" class="dash-btn dash-btn--secondary dash-btn--sm" @click="download('jsonl')">JSON Lines</button>
          </div>
        </template>
        <p v-else class="dash-note">{{ words().exportEnterprise }}</p>
      </section>
    </aside>
  </div>
</template>

<style scoped>
.history-grid { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 24px; align-items: start; }
.history-main { display: grid; gap: 12px; justify-items: start; min-width: 0; }
.history-main > * { justify-self: stretch; }
.history-main > .history-more { justify-self: start; }
.history-toolbar { display: flex; align-items: center; gap: 10px; }
.history-label { color: var(--color-muted); font-size: var(--text-sm); font-weight: 600; }
.history-filter { width: 12rem; }
.history-table { padding: 0; overflow: hidden; }
.history-time { width: 12rem; color: var(--color-muted); white-space: nowrap; }
.history-side { display: grid; gap: 16px; }
.history-card { gap: 10px; }
.history-card h2 { margin: 0; color: var(--color-heading); font-size: var(--text-md); font-weight: 600; }
.history-keep { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.history-keep input { width: 6.5rem; min-height: 32px; padding: 0 10px; border: 1px solid var(--color-control-line); border-radius: var(--radius-md); background: var(--color-control); color: var(--color-ink); font: inherit; font-size: var(--text-base); }
.history-keep label { color: var(--color-muted); font-size: var(--text-base); }
.history-export { display: flex; flex-wrap: wrap; gap: 8px; }
@media (max-width: 1000px) { .history-grid { grid-template-columns: 1fr; } .history-time { width: auto; } }
</style>
