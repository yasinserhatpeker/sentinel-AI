import { defineStore } from "pinia";
import { ref } from "vue";

import { getInbox, getUnreadCount, markRead } from "../notifications/service";
import type { InboxItem } from "../notifications/types";
import { useSessionStore } from "./session";

const POLL_MS = 30_000;
export const RECENT_LIMIT = 6;
/** More arrivals than this at once become one summary notice instead of one each. */
export const ARRIVAL_NOTICE_LIMIT = 2;

/**
 * The unread count for the menu and the top-bar bell, the newest few for the bell's panel,
 * and the notifications that arrived since the last check (shown once as an in-app notice).
 * Refreshed every 30 seconds while the tab is visible.
 */
export const useNotificationsStore = defineStore("notifications", () => {
  const session = useSessionStore();
  const unread = ref(0);
  const recent = ref<InboxItem[]>([]);
  const recentLoading = ref(false);
  const recentFailed = ref(false);
  /** Set when new notifications arrive; the bell shows them once and clears it. */
  const arrived = ref<{ items: InboxItem[]; count: number } | null>(null);
  let counted = false;
  let timer: number | undefined;

  async function refresh() {
    let count: number;
    try {
      count = (await session.withFreshAccess((token) => getUnreadCount(token))).count;
    } catch {
      return; // The badge is a hint; a failed count keeps the last value.
    }
    const grew = counted && count > unread.value ? count - unread.value : 0;
    unread.value = count;
    counted = true;
    if (!grew) return;
    try {
      const page = await session.withFreshAccess((token) => getInbox(token, { unread: true }));
      arrived.value = { items: page.results.slice(0, grew), count: grew };
      recent.value = mergeRecent(page.results, recent.value);
    } catch {
      // The count already moved; the notice is skipped.
    }
  }

  async function loadRecent() {
    recentLoading.value = true;
    recentFailed.value = false;
    try {
      recent.value = (await session.withFreshAccess((token) => getInbox(token))).results.slice(0, RECENT_LIMIT);
    } catch {
      recentFailed.value = true;
    } finally {
      recentLoading.value = false;
    }
  }

  function takeArrived() {
    const value = arrived.value;
    arrived.value = null;
    return value;
  }

  function start() {
    void refresh();
    window.clearInterval(timer);
    timer = window.setInterval(() => { if (document.visibilityState === "visible") void refresh(); }, POLL_MS);
  }

  function stop() {
    window.clearInterval(timer);
    timer = undefined;
    counted = false;
  }

  async function read(target: { ids: string[] } | { all: true }) {
    await session.withFreshAccess((token) => markRead(token, target));
    const now = new Date().toISOString();
    const ids = "ids" in target ? new Set(target.ids) : null;
    recent.value = recent.value.map((item) => (!item.read_at && (!ids || ids.has(item.id)) ? { ...item, read_at: now } : item));
    await refresh();
  }

  return { unread, recent, recentLoading, recentFailed, arrived, refresh, loadRecent, takeArrived, start, stop, read };
});

/** Newest first, no duplicates, at most RECENT_LIMIT. */
export function mergeRecent(incoming: InboxItem[], current: InboxItem[]): InboxItem[] {
  const seen = new Set<string>();
  return [...incoming, ...current]
    .filter((item) => (seen.has(item.id) ? false : (seen.add(item.id), true)))
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .slice(0, RECENT_LIMIT);
}
