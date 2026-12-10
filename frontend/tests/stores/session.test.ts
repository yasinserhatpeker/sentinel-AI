import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AUTH_MIN_VISIBLE_MS, RESTORE_DELAY_MS, RESTORE_MIN_VISIBLE_MS, hideDelay, showDelay } from "../../src/composables/auth-transition";

const login = vi.fn();
const logout = vi.fn();
const refresh = vi.fn();
vi.mock("../../src/api/auth", () => ({
  initialiseCsrf: () => Promise.resolve(),
  login: (...args: unknown[]) => login(...args),
  logout: (...args: unknown[]) => logout(...args),
  refresh: (...args: unknown[]) => refresh(...args),
}));

const { useSessionStore } = await import("../../src/stores/session");

const session = { access: "access", user: { username: "operator", role: "operator" as const } };

describe("session auth transition", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    login.mockReset();
    logout.mockReset();
    refresh.mockReset();
  });

  it("keeps signing-in after success until a dashboard page is reached", async () => {
    login.mockResolvedValue(session);
    const store = useSessionStore();
    const pending = store.signIn("operator", "secret");
    expect(store.transition).toBe("signing-in");
    await pending;
    store.settleTransition(false);
    expect(store.transition).toBe("signing-in");
    store.settleTransition(true);
    expect(store.transition).toBeNull();
  });

  it("ends signing-in at once when the sign-in fails", async () => {
    login.mockRejectedValue(new Error("denied"));
    const store = useSessionStore();
    await expect(store.signIn("operator", "wrong")).rejects.toThrow("denied");
    expect(store.transition).toBeNull();
    expect(store.isAuthenticated).toBe(false);
  });

  it("keeps signing-out until a public page is reached", async () => {
    login.mockResolvedValue(session);
    logout.mockResolvedValue(undefined);
    const store = useSessionStore();
    await store.signIn("operator", "secret");
    store.settleTransition(true);
    await store.signOut();
    expect(store.transition).toBe("signing-out");
    store.settleTransition(true);
    expect(store.transition).toBe("signing-out");
    store.settleTransition(false);
    expect(store.transition).toBeNull();
  });

  it("shows restoring only without a session and ends it on any page", () => {
    const store = useSessionStore();
    store.beginRestore();
    expect(store.transition).toBe("restoring");
    store.settleTransition(false);
    expect(store.transition).toBeNull();
  });

  it("does not show restoring when a session is already in memory", async () => {
    login.mockResolvedValue(session);
    const store = useSessionStore();
    await store.signIn("operator", "secret");
    store.settleTransition(true);
    store.beginRestore();
    expect(store.transition).toBeNull();
  });
});

describe("showDelay", () => {
  it("shows sign-in and sign-out at once and delays only a restore", () => {
    expect(showDelay("signing-in")).toBe(0);
    expect(showDelay("signing-out")).toBe(0);
    expect(showDelay("restoring")).toBe(RESTORE_DELAY_MS);
  });
});

describe("hideDelay", () => {
  it("keeps sign-in and sign-out up for two seconds", () => {
    expect(AUTH_MIN_VISIBLE_MS).toBe(2000);
    expect(hideDelay("signing-in", 1000, 1300, false)).toBe(1700);
    expect(hideDelay("signing-out", 1000, 1000 + 2050, false)).toBe(0);
  });

  it("keeps a restore up only long enough to read", () => {
    expect(hideDelay("restoring", 1000, 1100, false)).toBe(RESTORE_MIN_VISIBLE_MS - 100);
  });

  it("hides at once after a failed sign-in", () => {
    expect(hideDelay("signing-in", 1000, 1010, true)).toBe(0);
  });
});
