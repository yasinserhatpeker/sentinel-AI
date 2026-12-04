/**
 * A state change held for a short undo window. `cancel` drops it without a request;
 * `flush` sends it at once (route leave, unmount); otherwise it runs when the timer ends.
 * The action runs at most once.
 */
export interface HeldAction {
  cancel(): boolean;
  flush(): Promise<void>;
  readonly pending: boolean;
}

export const UNDO_WINDOW_MS = 5_000;

export function holdAction(run: () => Promise<void> | void, delayMs = UNDO_WINDOW_MS, timers = { set: setTimeout, clear: clearTimeout }): HeldAction {
  let state: "pending" | "done" | "cancelled" = "pending";
  const fire = async () => {
    if (state !== "pending") return;
    state = "done";
    timers.clear(handle);
    await run();
  };
  const handle = timers.set(() => { void fire(); }, delayMs);
  return {
    cancel() {
      if (state !== "pending") return false;
      state = "cancelled";
      timers.clear(handle);
      return true;
    },
    flush: fire,
    get pending() { return state === "pending"; },
  };
}
