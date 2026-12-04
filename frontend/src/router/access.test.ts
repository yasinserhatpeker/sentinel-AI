import { describe, expect, it } from "vitest";

import { resolveAccess, safeNextPath } from "./access";

describe("safeNextPath", () => {
  it("keeps dashboard paths with their query", () => {
    expect(safeNextPath("/olaylar/1b2c")).toBe("/olaylar/1b2c");
    expect(safeNextPath("/servisler/orders-api?aralik=6h")).toBe("/servisler/orders-api?aralik=6h");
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
