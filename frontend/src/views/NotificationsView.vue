<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import StatusPill from "../components/dashboard/StatusPill.vue";
import { severityTone } from "../incidents/status-tone";
import SegmentedTabs from "../components/dashboard/SegmentedTabs.vue";
import { defineCopy, intlLocale } from "../i18n";
import { inboxLine, notificationCopy } from "../notifications/labels";
import { getInbox } from "../notifications/service";
import type { InboxItem } from "../notifications/types";
import { useNotificationsStore } from "../stores/notifications";
import { useSessionStore } from "../stores/session";
import { useToastStore } from "../stores/toast";

const words = defineCopy({
  tr: {
    all: "Hepsi", unread: "Okunmamış", markAll: "Hepsini okundu işaretle", more: "Daha eski bildirimler", loading: "Yükleniyor",
    empty: "Henüz bildirim yok.", emptyUnread: "Okunmamış bildirim yok.", failed: "Bildirimler yüklenemedi. Sayfayı yenileyin.",
    show: "Göster", settings: "Bildirim ayarları", newLabel: "Yeni",
    select: "Seç", doneSelecting: "Bitti", selectAll: "Görünenleri seç", picked: (count: number) => `${count} bildirim seçildi`, markPicked: "Okundu işaretle", clearPicked: "Seçimi temizle",
    pick: (line: string) => `${line} seç`, bulk: "Toplu işlem",
    emptyNote: "Bir olay açıldığında ya da kapandığında burada görürsünüz. Hangi olayların bildirileceğini ayarlardan seçebilirsiniz.",
  },
  en: {
    all: "All", unread: "Unread", markAll: "Mark all as read", more: "Older notifications", loading: "Loading",
    empty: "No notifications yet.", emptyUnread: "No unread notifications.", failed: "Couldn't load notifications. Refresh the page.",
    show: "Show", settings: "Notification settings", newLabel: "New",
    select: "Select", doneSelecting: "Done", selectAll: "Select shown", picked: (count: number) => `${count} selected`, markPicked: "Mark as read", clearPicked: "Clear selection",
    pick: (line: string) => `Select ${line}`, bulk: "Bulk actions",
    emptyNote: "When an incident opens or closes, you'll see it here. Choose which incidents notify you in settings.",
  },
});

const session = useSessionStore();
const notifications = useNotificationsStore();
const toasts = useToastStore();
const items = ref<InboxItem[]>([]);
const nextBefore = ref<string | null>(null);
const loading = ref(true);
const failed = ref(false);
const filter = ref<"all" | "unread">("all");
const tabs = computed(() => [
  { value: "all" as const, label: words().all },
  { value: "unread" as const, label: words().unread, count: notifications.unread },
]);

function when(value: string) {
  return new Intl.DateTimeFormat(intlLocale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

async function load(reset = true) {
  loading.value = true;
  failed.value = false;
  try {
    const page = await session.withFreshAccess((token) => getInbox(token, { unread: filter.value === "unread", before: reset ? undefined : nextBefore.value ?? undefined }));
    items.value = reset ? page.results : [...items.value, ...page.results];
    nextBefore.value = page.next_before;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}

function choose(value: "all" | "unread") {
  filter.value = value;
  checked.value = new Set();
  void load();
}

async function open(item: InboxItem) {
  if (item.read_at) return;
  item.read_at = new Date().toISOString();
  await notifications.read({ ids: [item.id] }).catch(() => undefined);
}

// Several rows at once (AC12): only unread ones are sent.
const checked = ref(new Set<string>());
// Checkboxes appear only after "Select" (spec dashboard-landing-language AC4).
const selecting = ref(false);
function stopSelecting() {
  selecting.value = false;
  checked.value = new Set();
}
function toggle(id: string) { const next = new Set(checked.value); if (next.has(id)) next.delete(id); else next.add(id); checked.value = next; }
const allChecked = computed(() => items.value.length > 0 && items.value.every((item) => checked.value.has(item.id)));
function toggleAll() { checked.value = allChecked.value ? new Set() : new Set(items.value.map((item) => item.id)); }
async function markPicked() {
  const ids = items.value.filter((item) => checked.value.has(item.id) && !item.read_at).map((item) => item.id);
  checked.value = new Set();
  if (!ids.length) return;
  try {
    await notifications.read({ ids });
    const now = new Date().toISOString();
    items.value = filter.value === "unread" ? items.value.filter((item) => !ids.includes(item.id)) : items.value.map((item) => (ids.includes(item.id) ? { ...item, read_at: now } : item));
  } catch {
    toasts.error(notificationCopy().failed);
  }
}

async function markAll() {
  try {
    await notifications.read({ all: true });
    const now = new Date().toISOString();
    items.value = filter.value === "unread" ? [] : items.value.map((item) => ({ ...item, read_at: item.read_at ?? now }));
  } catch {
    toasts.error(notificationCopy().failed);
  }
}

onMounted(() => {
  void load();
  void notifications.refresh();
});
</script>

<template>
  <Teleport defer to="#dash-head-actions">
    <RouterLink class="dash-btn dash-btn--ghost" :to="{ name: 'settings' }">{{ words().settings }}</RouterLink>
    <button type="button" class="dash-btn dash-btn--secondary" :disabled="!notifications.unread" @click="markAll">{{ words().markAll }}</button>
  </Teleport>
  <section class="inbox" aria-labelledby="inbox-title">
    <h2 id="inbox-title" class="sr-only">{{ words().show }}</h2>
    <SegmentedTabs :model-value="filter" :options="tabs" :label="words().show" @update:model-value="choose" />
    <p v-if="failed" class="dash-notice dash-notice--error" role="alert">{{ words().failed }}</p>
    <LoadingSkeleton v-else-if="loading && !items.length" variant="records" :lines="5" />
    <div v-if="items.length && !failed" class="inbox-bulk" :class="{ 'is-active': checked.size }" role="group" :aria-label="words().bulk">
      <button v-if="!selecting" type="button" class="dash-btn dash-btn--ghost dash-btn--sm inbox-select" @click="selecting = true">{{ words().select }}</button>
      <template v-else>
      <label class="inbox-all"><input type="checkbox" :checked="allChecked" :indeterminate.prop="checked.size > 0 && !allChecked" @change="toggleAll" />{{ checked.size ? words().picked(checked.size) : words().selectAll }}</label>
      <template v-if="checked.size">
        <button type="button" class="dash-btn dash-btn--secondary dash-btn--sm" @click="markPicked">{{ words().markPicked }}</button>
        <button type="button" class="dash-btn dash-btn--ghost dash-btn--sm" @click="checked = new Set()">{{ words().clearPicked }}</button>
      </template>
      <button type="button" class="dash-btn dash-btn--ghost dash-btn--sm" @click="stopSelecting">{{ words().doneSelecting }}</button>
      </template>
    </div>
    <ol v-if="!failed && !(loading && !items.length) && items.length" class="inbox-list">
      <li v-for="item in items" :key="item.id" :class="{ 'inbox-item--unread': !item.read_at, 'is-selecting': selecting }">
        <input v-if="selecting" type="checkbox" class="inbox-check" :checked="checked.has(item.id)" :aria-label="words().pick(inboxLine(item))" @change="toggle(item.id)" />
        <RouterLink :to="{ name: 'incidents', params: { id: item.incident_id } }" @click="open(item)">
          <span class="inbox-dot" aria-hidden="true" />
          <span class="inbox-text">
            <strong>{{ inboxLine(item) }}</strong>
            <small>{{ notificationCopy().events[item.event] }}</small>
          </span>
          <!-- Severity is its own word; once resolved it is history, so it loses its colour (AC6). -->
          <StatusPill :tone="item.event === 'incident.resolved' ? 'grey' : severityTone(item.severity)" :label="notificationCopy().severity[item.severity] ?? item.severity" />
          <time class="inbox-time" :datetime="item.created_at">{{ when(item.created_at) }}</time>
          <span v-if="!item.read_at" class="sr-only">{{ words().newLabel }}</span>
        </RouterLink>
      </li>
    </ol>
    <div v-else-if="!failed && !loading" class="dash-empty">
      <p><strong>{{ filter === "unread" ? words().emptyUnread : words().empty }}</strong></p>
      <p>{{ words().emptyNote }}</p>
      <RouterLink class="dash-btn dash-btn--secondary dash-btn--sm" :to="{ name: 'settings' }">{{ words().settings }}</RouterLink>
    </div>
    <button v-if="nextBefore" type="button" class="dash-btn dash-btn--secondary inbox-more" :disabled="loading" @click="load(false)">{{ loading ? words().loading : words().more }}</button>
  </section>
</template>

<style scoped>
.inbox { display: grid; gap: 14px; justify-items: start; }
/* Ruled rows, no box around the list (spec dashboard-landing-language AC3). */
.inbox-list { display: grid; width: 100%; margin: 0; padding: 0; border-top: 1px solid var(--color-line-strong); border-bottom: 1px solid var(--color-line); list-style: none; }
.inbox-list li { position: relative; }
.inbox-list li + li { border-top: 1px solid var(--color-line); }
.inbox-check { position: absolute; z-index: 1; top: 50%; left: 8px; width: 16px; height: 16px; margin: -8px 0 0; accent-color: var(--select-mark); cursor: pointer; }
.inbox-bulk { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px; width: 100%; box-sizing: border-box; min-height: 30px; }
.inbox-select { margin-left: auto; }
.inbox-all { display: inline-flex; align-items: center; gap: 8px; margin-right: auto; color: var(--color-muted); font-size: var(--text-sm); cursor: pointer; }
.inbox-bulk.is-active .inbox-all { color: var(--select-ink); font-weight: 600; }
.inbox-all input { width: 16px; height: 16px; margin: 0; accent-color: var(--select-mark); }
.inbox-list a { display: grid; grid-template-columns: 8px minmax(0, 1fr) auto 140px; align-items: center; gap: 14px; padding: 12px 8px; color: inherit; text-decoration: none; }
.inbox-list li.is-selecting a { padding-left: 36px; }
@media (hover: hover) { .inbox-list a:hover { background: var(--color-surface); } }
.inbox-list a:focus-visible { outline: 2px solid var(--color-focus); outline-offset: -2px; }
.inbox-dot { width: 8px; height: 8px; border-radius: 50%; background: transparent; }
.inbox-item--unread .inbox-dot { background: var(--select-mark); }
.inbox-text { display: grid; gap: 2px; min-width: 0; }
.inbox-text strong { color: var(--color-ink); font-size: var(--text-base); font-weight: 500; overflow-wrap: anywhere; }
.inbox-item--unread .inbox-text strong { color: var(--color-heading); font-weight: 600; }
.inbox-text small { color: var(--color-muted); font-size: var(--text-sm); }
.inbox-time { color: var(--color-muted); font-size: var(--text-sm); text-align: right; white-space: nowrap; }
.inbox-empty { padding: 12px 0; }
@media (max-width: 640px) { .inbox-list a { grid-template-columns: 8px minmax(0, 1fr) auto; } .inbox-time { grid-column: 2 / -1; text-align: left; } }
</style>
