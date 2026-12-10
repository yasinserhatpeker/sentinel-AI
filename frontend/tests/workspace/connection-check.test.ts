import { describe, expect, it } from "vitest";

import { CHECK_INTERVAL_MS, CHECK_LIMIT_MS, createConnectionCheck, type CheckState, type ServicePair } from "../../src/workspace/connection-check";

/** A manual clock: `advance` runs due timers in order and waits for their refresh. */
function harness(initial: ServicePair[] = []) {
  let time = 0;
  let services = [...initial];
  let hidden = false;
  let refreshes = 0;
  const timers: { at: number; run: () => void; id: number }[] = [];
  const states: CheckState[] = [];
  const announced: string[][] = [];
  let nextId = 1;
  const check = createConnectionCheck({
    refresh: async () => { refreshes += 1; },
    services: () => services,
    onNew: (names) => announced.push(names),
    onState: (state) => states.push(state),
    hidden: () => hidden,
    now: () => time,
    schedule: (run, ms) => { const id = nextId++; timers.push({ at: time + ms, run, id }); return id; },
    cancel: (handle) => { const index = timers.findIndex((timer) => timer.id === handle); if (index >= 0) timers.splice(index, 1); },
  });
  async function advance(ms: number) {
    const end = time + ms;
    for (;;) {
      timers.sort((a, b) => a.at - b.at);
      const due = timers[0];
      if (!due || due.at > end) break;
      timers.shift();
      time = due.at;
      due.run();
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    }
    time = end;
  }
  return {
    check, advance, states, announced,
    add: (service: string) => { services = [...services, { environment: "production", service }]; },
    hide: (value: boolean) => { hidden = value; },
    get refreshes() { return refreshes; },
    get pending() { return timers.length; },
  };
}

describe("connection check", () => {
  it("polls every five seconds and announces only services that arrive after the start", async () => {
    const h = harness([{ environment: "production", service: "old-api" }]);
    h.check.start();
    await h.advance(CHECK_INTERVAL_MS - 1);
    expect(h.refreshes).toBe(0);
    await h.advance(1);
    expect(h.refreshes).toBe(1);
    h.add("orders-api");
    await h.advance(CHECK_INTERVAL_MS);
    expect(h.announced).toEqual([["orders-api"]]);
    expect(h.check.state).toBe("connected");
    await h.advance(CHECK_INTERVAL_MS * 3);
    expect(h.refreshes).toBe(2);
    expect(h.pending).toBe(0);
  });

  it("stops after ten minutes without a new service", async () => {
    const h = harness();
    h.check.start();
    await h.advance(CHECK_LIMIT_MS + CHECK_INTERVAL_MS);
    expect(h.check.state).toBe("expired");
    expect(h.refreshes).toBeLessThanOrEqual(CHECK_LIMIT_MS / CHECK_INTERVAL_MS);
    expect(h.pending).toBe(0);
  });

  it("sends nothing while the tab is hidden and nothing after stop", async () => {
    const h = harness();
    h.check.start();
    h.hide(true);
    await h.advance(CHECK_INTERVAL_MS * 4);
    expect(h.refreshes).toBe(0);
    h.hide(false);
    await h.advance(CHECK_INTERVAL_MS);
    expect(h.refreshes).toBe(1);
    h.check.stop();
    await h.advance(CHECK_INTERVAL_MS * 4);
    expect(h.refreshes).toBe(1);
    expect(h.states.at(-1)).toBe("idle");
  });
});
