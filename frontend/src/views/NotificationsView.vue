<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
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
    intro: "Bu projedeki olaylarla ilgili size gelen bildirimler. Hangi bildirimlerin geleceğini Ayarlar'dan seçebilirsiniz.",
    all: "Hepsi", unread: "Okunmamış", markAll: "Hepsini okundu işaretle", more: "Daha eski bildirimler", loading: "Yükleniyor",
    empty: "Henüz bildirim yok.", emptyUnread: "Okunmamış bildirim yok.", failed: "Bildirimler yüklenemedi. Sayfayı yenileyin.",
    show: "Göster", settings: "Bildirim ayarları", newLabel: "Yeni",
  },
  en: {
    intro: "Notifications about incidents in this project. Choose which ones you get in Settings.",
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
  <p class="inbox-intro">{{ words().intro }} <RouterLink :to="{ name: 'settings' }">{{ words().settings }}</RouterLink></p>
  <section class="inbox-card dash-rise" aria-labelledby="inbox-title">
    <div class="dash-section-head">
      <h2 id="inbox-title" class="sr-only">{{ words().show }}</h2>
      <SegmentedTabs :model-value="filter" :options="tabs" :label="words().show" @update:model-value="choose" />
      <button type="button" class="dash-btn dash-btn--quiet inbox-mark" :disabled="!notifications.unread" @click="markAll">{{ words().markAll }}</button>
    </div>
    <p v-if="failed" class="inbox-note" role="alert">{{ words().failed }}</p>
    <LoadingSkeleton v-else-if="loading && !items.length" variant="records" :lines="5" />
    <ol v-else-if="items.length" class="inbox-list">
      <li v-for="item in items" :key="item.id" :class="{ 'inbox-item--unread': !item.read_at }">
        <RouterLink :to="{ name: 'incidents', params: { id: item.incident_id } }" @click="open(item)">
          <span class="inbox-dot" aria-hidden="true" />
          <span class="inbox-text">
            <strong>{{ inboxLine(item) }}</strong>
            <small>
              {{ notificationCopy().events[item.event] }} · {{ notificationCopy().severity[item.severity] ?? item.severity }} ·
              <time :datetime="item.created_at">{{ when(item.created_at) }}</time>
            </small>
          </span>
          <span v-if="!item.read_at" class="inbox-new">{{ words().newLabel }}</span>
        </RouterLink>
      </li>
    </ol>
    <p v-else class="inbox-note">{{ filter === "unread" ? words().emptyUnread : words().empty }}</p>
    <button v-if="nextBefore" type="button" class="dash-btn dash-btn--quiet" :disabled="loading" @click="load(false)">{{ loading ? words().loading : words().more }}</button>
  </section>
</template>

<style scoped>
.inbox-intro { margin: 0 0 20px; color: var(--color-muted); font-size: 15px; line-height: 1.6; }
.inbox-intro a { color: var(--color-primary); font-weight: 600; }
.inbox-card { display: flex; flex-direction: column; gap: 14px; padding: 22px 24px; border: 1px solid var(--color-line); border-radius: 16px; background: var(--color-card); }
.inbox-mark { min-height: 38px; padding: 0 14px; }
.inbox-note { margin: 0; color: var(--color-muted); font-size: 14px; }
.inbox-list { display: grid; margin: 0; padding: 0; border-top: 1px solid var(--color-line); list-style: none; }
.inbox-list li { border-bottom: 1px solid var(--color-line); }
.inbox-list a { display: grid; grid-template-columns: 10px minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 12px 4px; color: inherit; text-decoration: none; border-radius: 8px; }
.inbox-list a:hover { background: var(--color-control); }
.inbox-list a:focus-visible { outline: 2px solid var(--color-primary); outline-offset: 2px; }
.inbox-dot { width: 8px; height: 8px; border-radius: 50%; background: transparent; }
.inbox-item--unread .inbox-dot { background: var(--color-primary); }
.inbox-text { display: grid; gap: 3px; min-width: 0; }
.inbox-text strong { color: var(--color-ink); font-size: 14px; font-weight: 500; overflow-wrap: anywhere; }
.inbox-item--unread .inbox-text strong { color: var(--color-heading); font-weight: 650; }
.inbox-text small { color: var(--color-muted); font-size: 13px; }
.inbox-new { padding: 2px 8px; border-radius: 999px; background: var(--color-primary); color: var(--color-on-primary); font-size: 12px; font-weight: 650; }
</style>
