import { describe, expect, it } from "vitest";

import { anomaliesRedirect, resolveAccess, safeNextPath } from "../../src/router/access";

describe("safeNextPath", () => {
  it("keeps dashboard paths with their query", () => {
    expect(safeNextPath("/olaylar/1b2c")).toBe("/olaylar/1b2c");
    expect(safeNextPath("/servisler/orders-api?aralik=6h")).toBe("/servisler/orders-api?aralik=6h");
    expect(safeNextPath("/ana-sayfa")).toBe("/ana-sayfa");
    expect(safeNextPath("/kurulum")).toBe("/kurulum");
  });

  it("drops external, protocol-relative and public destinations", () => {
    for (const value of ["https://example.test", "//example.test/olaylar", "/\\example.test", "/login", "/", "/genel-durumx", 42, undefined]) {
      expect(safeNextPath(value)).toBeNull();
    }
  });
});

describe("resolveAccess", () => {
  const dashboard = { fullPath: "/olaylar/42", requiresAuth: true, redirectIfAuthenticated: false };
  const login = { fullPath: "/login", requiresAuth: false, redirectIfAuthenticated: true };

  it("sends an anonymous visitor to login and remembers the destination", () => {
    expect(resolveAccess(dashboard, false)).toBe("/login?next=%2Folaylar%2F42");
  });

  it("lets a signed-in user through", () => {
    expect(resolveAccess(dashboard, true)).toBe(true);
  });

  it("returns a signed-in user from login to the safe destination or home", () => {
    expect(resolveAccess({ ...login, next: "/olaylar/42" }, true)).toBe("/olaylar/42");
    expect(resolveAccess({ ...login, next: "https://example.test" }, true)).toBe("/genel-durum");
    expect(resolveAccess(login, false)).toBe(true);
  });
});

describe("anomalies redirect", () => {
  const id = "0f8fad5b-d9cb-469f-a165-70867728950e";
  it("sends old anomaly links to service detail and keeps the decision", () => {
    expect(anomaliesRedirect({ karar: id })).toEqual({ path: "/servisler", query: { karar: id } });
    expect(anomaliesRedirect({ karar: id, servis: "payments-api" })).toEqual({ path: "/servisler/payments-api", query: { karar: id } });
    expect(anomaliesRedirect({})).toEqual({ path: "/servisler", query: {} });
  });

  it("drops malformed ids and service names", () => {
    expect(anomaliesRedirect({ karar: "javascript:alert(1)", servis: "../x" })).toEqual({ path: "/servisler", query: {} });
  });
});
