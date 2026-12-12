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
  },
  en: {
    all: "All", unread: "Unread", markAll: "Mark all as read", more: "Older notifications", loading: "Loading",
    empty: "No notifications yet.", emptyUnread: "No unread notifications.", failed: "Couldn't load notifications. Refresh the page.",
    show: "Show", settings: "Notification settings", newLabel: "New",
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
  void load();
}

async function open(item: InboxItem) {
  if (item.read_at) return;
  item.read_at = new Date().toISOString();
  await notifications.read({ ids: [item.id] }).catch(() => undefined);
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
    <ol v-else-if="items.length" class="inbox-list">
      <li v-for="item in items" :key="item.id" :class="{ 'inbox-item--unread': !item.read_at }">
        <RouterLink :to="{ name: 'incidents', params: { id: item.incident_id } }" @click="open(item)">
          <span class="inbox-dot" aria-hidden="true" />
          <span class="inbox-text">
            <strong>{{ inboxLine(item) }}</strong>
            <small>{{ notificationCopy().events[item.event] }}</small>
          </span>
          <StatusPill :tone="item.event === 'incident.resolved' ? 'green' : severityTone(item.severity)" :label="notificationCopy().severity[item.severity] ?? item.severity" plain />
          <time class="inbox-time" :datetime="item.created_at">{{ when(item.created_at) }}</time>
          <span v-if="!item.read_at" class="sr-only">{{ words().newLabel }}</span>
        </RouterLink>
      </li>
    </ol>
    <p v-else class="dash-note inbox-empty">{{ filter === "unread" ? words().emptyUnread : words().empty }}</p>
    <button v-if="nextBefore" type="button" class="dash-btn dash-btn--secondary inbox-more" :disabled="loading" @click="load(false)">{{ loading ? words().loading : words().more }}</button>
  </section>
</template>

<style scoped>
.inbox { display: grid; gap: 14px; justify-items: start; }
.inbox-list { display: grid; width: 100%; margin: 0; padding: 0; overflow: hidden; border: 1px solid var(--color-line); border-radius: var(--radius-lg); background: var(--color-card); list-style: none; }
.inbox-list li + li { border-top: 1px solid var(--color-line); }
.inbox-list a { display: grid; grid-template-columns: 8px minmax(0, 1fr) auto 140px; align-items: center; gap: 14px; padding: 12px 16px; color: inherit; text-decoration: none; }
@media (hover: hover) { .inbox-list a:hover { background: var(--color-surface); } }
.inbox-list a:focus-visible { outline: 2px solid var(--color-focus); outline-offset: -2px; }
.inbox-dot { width: 8px; height: 8px; border-radius: 50%; background: transparent; }
.inbox-item--unread .inbox-dot { background: var(--tint-blue-mark); }
.inbox-text { display: grid; gap: 2px; min-width: 0; }
.inbox-text strong { color: var(--color-ink); font-size: var(--text-base); font-weight: 500; overflow-wrap: anywhere; }
.inbox-item--unread .inbox-text strong { color: var(--color-heading); font-weight: 600; }
.inbox-text small { color: var(--color-muted); font-size: var(--text-sm); }
.inbox-time { color: var(--color-muted); font-size: var(--text-sm); text-align: right; white-space: nowrap; }
.inbox-empty { padding: 12px 0; }
@media (max-width: 640px) { .inbox-list a { grid-template-columns: 8px minmax(0, 1fr) auto; } .inbox-time { grid-column: 2 / -1; text-align: left; } }
</style>
