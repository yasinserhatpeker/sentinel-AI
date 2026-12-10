import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TOAST_LIMIT, useToastStore } from "../../src/stores/toast";

describe("toast store", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal("window", globalThis);
    setActivePinia(createPinia());
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows the newest first, keeps at most three and times out by variant", () => {
    const toasts = useToastStore();
    toasts.success("Bir");
    toasts.info("İki");
    toasts.error("Üç");
    toasts.success("Dört");
    expect(toasts.items.map((item) => item.message)).toEqual(["Dört", "Üç", "İki"]);
    expect(toasts.items).toHaveLength(TOAST_LIMIT);
    vi.advanceTimersByTime(5000);
    expect(toasts.items.map((item) => item.message)).toEqual(["Üç"]);
    vi.advanceTimersByTime(3000);
    expect(toasts.items).toHaveLength(0);
  });

  it("does not stack the same message twice in a row", () => {
    const toasts = useToastStore();
    toasts.error("Bağlantı kurulamadı.");
    vi.advanceTimersByTime(6000);
    toasts.error("Bağlantı kurulamadı.");
    expect(toasts.items).toHaveLength(1);
    vi.advanceTimersByTime(6000);
    expect(toasts.items).toHaveLength(1); // the repeat restarted the clock
  });

  it("pauses while hovered and continues with the remaining time", () => {
    const toasts = useToastStore();
    const id = toasts.success("Proje adı güncellendi.");
    vi.advanceTimersByTime(3000);
    toasts.pause(id);
    vi.advanceTimersByTime(60_000);
    expect(toasts.items).toHaveLength(1);
    toasts.resume(id);
    vi.advanceTimersByTime(1999);
    expect(toasts.items).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(toasts.items).toHaveLength(0);
  });

  it("runs an action once and closes the toast", () => {
    const toasts = useToastStore();
    const run = vi.fn();
    const id = toasts.success("Olay incelemeye alındı.", { action: { label: "Geri al", run }, durationMs: 6000 });
    toasts.runAction(id);
    toasts.runAction(id);
    expect(run).toHaveBeenCalledTimes(1);
    expect(toasts.items).toHaveLength(0);
  });

  it("closes on demand", () => {
    const toasts = useToastStore();
    const id = toasts.info("Kopyalandı.");
    toasts.dismiss(id);
    expect(toasts.items).toHaveLength(0);
  });

  it("repeats a flashed result once after a page load", () => {
    const storage = new Map<string, string>();
    vi.stubGlobal("sessionStorage", { getItem: (key: string) => storage.get(key) ?? null, setItem: (key: string, value: string) => storage.set(key, value), removeItem: (key: string) => storage.delete(key) });
    const toasts = useToastStore();
    toasts.flash({ variant: "success", message: "Mağaza projesi oluşturuldu." });
    expect(toasts.items).toHaveLength(0);
    toasts.consumeFlash();
    toasts.consumeFlash();
    expect(toasts.items.map((item) => [item.variant, item.message])).toEqual([["success", "Mağaza projesi oluşturuldu."]]);
  });
});
