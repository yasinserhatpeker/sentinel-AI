/**
 * Bounded live check for the Kurulum page: re-reads the project until a new service
 * arrives. One request at a time, no requests while the tab is hidden, and a hard stop
 * after the time limit so a forgotten tab never polls forever.
 */

export const CHECK_INTERVAL_MS = 5_000;
export const CHECK_LIMIT_MS = 10 * 60_000;

export type CheckState = "idle" | "waiting" | "connected" | "expired";

export interface ServicePair { environment: string; service: string }

export interface ConnectionCheckOptions {
  refresh: () => Promise<void>;
  services: () => ServicePair[];
  onNew: (services: string[]) => void;
  onState: (state: CheckState) => void;
  hidden?: () => boolean;
  now?: () => number;
  schedule?: (run: () => void, ms: number) => unknown;
  cancel?: (handle: unknown) => void;
  intervalMs?: number;
  limitMs?: number;
}

const key = (item: ServicePair) => `${item.environment}/${item.service}`;

export function createConnectionCheck(options: ConnectionCheckOptions) {
  const now = options.now ?? (() => Date.now());
  const schedule = options.schedule ?? ((run, ms) => window.setTimeout(run, ms));
  const cancel = options.cancel ?? ((handle) => window.clearTimeout(handle as number));
  const hidden = options.hidden ?? (() => document.visibilityState === "hidden");
  const interval = options.intervalMs ?? CHECK_INTERVAL_MS;
  const limit = options.limitMs ?? CHECK_LIMIT_MS;

  let state: CheckState = "idle";
  let known = new Set<string>();
  let startedAt = 0;
  let timer: unknown = null;
  let busy = false;

  function set(next: CheckState) {
    state = next;
    options.onState(next);
  }

  function clear() {
    if (timer !== null) cancel(timer);
    timer = null;
  }

  async function tick() {
    timer = null;
    if (state !== "waiting") return;
    if (now() - startedAt >= limit) {
      set("expired");
      return;
    }
    if (!busy && !hidden()) {
      busy = true;
      try {
        await options.refresh();
      } catch {
        // A failed read is retried at the next tick.
      } finally {
        busy = false;
      }
      if (state !== "waiting") return;
      const fresh = options.services().filter((item) => !known.has(key(item)));
      if (fresh.length) {
        fresh.forEach((item) => known.add(key(item)));
        options.onNew(fresh.map((item) => item.service));
        set("connected");
        return;
      }
    }
    timer = schedule(() => void tick(), interval);
  }

  return {
    get state() { return state; },
    /** Services already in the project are the baseline; only later ones count. */
    start() {
      clear();
      known = new Set(options.services().map(key));
      startedAt = now();
      set("waiting");
      timer = schedule(() => void tick(), interval);
    },
    stop() {
      clear();
      if (state === "waiting") set("idle");
    },
  };
}
