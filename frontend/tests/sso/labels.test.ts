import { afterEach, describe, expect, it } from "vitest";

import { setLocale } from "../../src/i18n";
import { ssoMessage, ssoMessages } from "../../src/sso/labels";
import { startUrl } from "../../src/sso/service";

describe("single sign-on", () => {
  afterEach(() => setLocale("tr"));

  it("builds the start address only for a well-formed project name", () => {
    expect(startUrl("  Acme ")).toBe("/api/auth/v1/sso/acme/start/");
    expect(startUrl("acme-eu-2")).toBe("/api/auth/v1/sso/acme-eu-2/start/");
    for (const bad of ["", "../x", "acme/start", "-acme", "a".repeat(49), "acme?x=1"]) expect(startUrl(bad)).toBeNull();
  });

  it("explains every refusal in plain words in both languages, with a fallback", () => {
    for (const locale of ["tr", "en"] as const) {
      setLocale(locale);
      const codes = Object.keys(ssoMessages());
      expect(codes).toContain("sso_link_required");
      for (const code of codes) expect(ssoMessage(code)).not.toMatch(/sso_|oidc|token/i);
      expect(ssoMessage("something_new")).toBe(ssoMessages().other);
      expect(ssoMessage(null)).toBe(ssoMessages().other);
    }
  });
});
