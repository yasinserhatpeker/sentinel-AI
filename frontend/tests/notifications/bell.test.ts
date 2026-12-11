import { afterEach, describe, expect, it } from "vitest";

import { setLocale } from "../../src/i18n";
import { arrivalNotice, relativeTime } from "../../src/notifications/labels";
import type { InboxItem } from "../../src/notifications/types";
import { mergeRecent, RECENT_LIMIT } from "../../src/stores/notifications";

const item = (id: string, created_at: string): InboxItem => ({
  id, incident_id: `i-${id}`, event: "incident.opened", severity: "warning", root_service: "checkout-api",
  incident_status: "open", created_at, read_at: null,
});

describe("notification bell", () => {
  afterEach(() => setLocale("tr"));

  it("announces one arrival by its line and several by their count", () => {
    expect(arrivalNotice({ items: [item("a", "2026-12-11T10:00:00Z")], count: 1 })).toBe("Yeni bildirim: checkout-api üzerinde yeni bir olay açıldı");
    expect(arrivalNotice({ items: [item("a", "2026-12-11T10:00:00Z")], count: 4 })).toBe("4 yeni bildirim");
    setLocale("en");
    expect(arrivalNotice({ items: [], count: 2 })).toBe("2 new notifications");
  });

  it("keeps the newest few without duplicates", () => {
    const older = Array.from({ length: RECENT_LIMIT }, (_, index) => item(`o${index}`, `2026-12-10T0${index}:00:00Z`));
    const merged = mergeRecent([item("n", "2026-12-11T10:00:00Z"), older[0]!], older);
    expect(merged).toHaveLength(RECENT_LIMIT);
    expect(merged[0]!.id).toBe("n");
    expect(new Set(merged.map((entry) => entry.id)).size).toBe(RECENT_LIMIT);
  });

  it("says how long ago in plain words", () => {
    const now = Date.parse("2026-12-11T12:00:00Z");
    expect(relativeTime("2026-12-11T11:59:30Z", "tr-TR", now)).toBe("az önce");
    expect(relativeTime("2026-12-11T11:55:00Z", "en-US", now)).toBe("5 min. ago");
    expect(relativeTime("2026-12-01T12:00:00Z", "en-US", now)).toMatch(/Dec 1, 2026/);
  });
});
