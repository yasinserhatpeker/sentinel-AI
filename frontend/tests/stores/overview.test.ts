import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SystemOverviewResponse } from "../../src/telemetry/types";

const getSystemOverview = vi.fn();
vi.mock("../../src/telemetry/service", () => ({ getSystemOverview: (...args: unknown[]) => getSystemOverview(...args) }));

const { useOverviewStore } = await import("../../src/stores/overview");

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

const overview = (services: number, unknown = 0) => ({ services: Array.from({ length: services }, (_, index) => ({ service: `s${index}` })), unknown_service_count: unknown }) as unknown as SystemOverviewResponse;

describe("overview store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    getSystemOverview.mockReset();
  });

  it("reports loading, not zero, before the first response", async () => {
    const pending = deferred<SystemOverviewResponse>();
    getSystemOverview.mockReturnValue(pending.promise);
    const store = useOverviewStore();
    expect(store.status).toBe("idle");
    const load = store.load();
    expect(store.status).toBe("loading");
    expect(store.data).toBeNull();
    pending.resolve(overview(2));
    await load;
    expect(store.status).toBe("ready");
  });

  it("marks stale services as partial and an empty system as empty", async () => {
    const store = useOverviewStore();
    getSystemOverview.mockResolvedValueOnce(overview(3, 1));
    await store.load();
    expect(store.status).toBe("partial");
    getSystemOverview.mockResolvedValueOnce(overview(0));
    await store.load();
    expect(store.status).toBe("empty");
  });

  it("drops a slower older response that arrives after a newer one", async () => {
    const older = deferred<SystemOverviewResponse>();
    const newer = deferred<SystemOverviewResponse>();
    getSystemOverview.mockReturnValueOnce(older.promise).mockReturnValueOnce(newer.promise);
    const store = useOverviewStore();
    const first = store.load();
    const second = store.load();
    newer.resolve(overview(5));
    await second;
    older.resolve(overview(1));
    await first;
    expect(store.data?.services).toHaveLength(5);
    expect(store.loading).toBe(false);
  });

  it("surfaces request failures as an error state", async () => {
    getSystemOverview.mockRejectedValueOnce(new Error("offline"));
    const store = useOverviewStore();
    await store.load();
    expect(store.status).toBe("error");
    expect(store.error).toBe("request_failed");
  });
});
