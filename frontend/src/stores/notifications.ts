import { defineStore } from "pinia";
import { ref } from "vue";

import { getUnreadCount, markRead } from "../notifications/service";
import { useSessionStore } from "./session";

const POLL_MS = 60_000;

/** The unread count in the menu. Refreshed every minute while the tab is visible. */
export const useNotificationsStore = defineStore("notifications", () => {
  const session = useSessionStore();
  const unread = ref(0);
  let timer: number | undefined;

  async function refresh() {
    try {
      unread.value = (await session.withFreshAccess((token) => getUnreadCount(token))).count;
    } catch {
      // The badge is a hint; a failed count keeps the last value.
    }
  }

  function start() {
    void refresh();
    window.clearInterval(timer);
    timer = window.setInterval(() => { if (document.visibilityState === "visible") void refresh(); }, POLL_MS);
  }

  function stop() {
    window.clearInterval(timer);
    timer = undefined;
  }

  async function read(target: { ids: string[] } | { all: true }) {
    await session.withFreshAccess((token) => markRead(token, target));
    await refresh();
  }

  return { unread, refresh, start, stop, read };
});
