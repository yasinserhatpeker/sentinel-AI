import { describe, expect, it } from "vitest";

import { setLocale } from "../../src/i18n";
import { deliveryLine, inboxLine, notificationError, unreadBadge } from "../../src/notifications/labels";

describe("notification labels", () => {
  it("describes inbox entries in plain words", () => {
    setLocale("tr");
    expect(inboxLine({ event: "incident.opened", root_service: "checkout-api" })).toBe("checkout-api üzerinde yeni bir olay açıldı");
    expect(inboxLine({ event: "incident.resolved", root_service: null })).toBe("silinmiş bir olay olayı kapandı");
    setLocale("en");
    expect(inboxLine({ event: "incident.severity_raised", root_service: "web" })).toBe("The incident on web got more severe");
    setLocale("tr");
  });

  it("shows each channel's last result", () => {
    const format = () => "12 Ara 15:20";
    expect(deliveryLine({ last_delivery: null }, format)).toBe("Henüz mesaj gönderilmedi");
    expect(deliveryLine({ last_delivery: { status: "sent", event: "incident.opened", at: "x", error_code: "" } }, format)).toBe("Son mesaj 12 Ara 15:20 gönderildi");
    expect(deliveryLine({ last_delivery: { status: "failed", event: "incident.opened", at: "x", error_code: "http_404" } }, format)).toContain("http_404");
  });

  it("explains server refusals and caps the badge", () => {
    expect(notificationError("notification_url_invalid")).toContain("webhook");
    expect(notificationError("something_new")).toBe("İşlem tamamlanamadı. Tekrar deneyin.");
    expect(unreadBadge(7)).toBe("7");
    expect(unreadBadge(140)).toBe("99+");
  });
});
