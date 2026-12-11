import { describe, expect, it } from "vitest";

import { invitationRedirect, resolveAccess, safeNextPath } from "../../src/router/access";
import { hasPendingInvitation, stashInvitation, takePendingInvitation } from "../../src/workspace/invitation";

describe("invitation links", () => {
  it("keeps the token in memory and hands it out once", () => {
    stashInvitation("  sntinv_abc  ");
    expect(hasPendingInvitation()).toBe(true);
    expect(takePendingInvitation()).toBe("sntinv_abc");
    expect(takePendingInvitation()).toBe("");
    expect(hasPendingInvitation()).toBe(false);
  });

  it("accepts the join, team and history pages as sign-in destinations", () => {
    expect(safeNextPath("/katil")).toBe("/katil");
    expect(safeNextPath("/ekip")).toBe("/ekip");
    expect(safeNextPath("/gecmis")).toBe("/gecmis");
  });

  it("moves the token out of the address before the sign-in redirect", () => {
    expect(invitationRedirect({ name: "join", hash: "#sntinv_secret" })).toEqual({ name: "join", replace: true });
    expect(takePendingInvitation()).toBe("sntinv_secret");
    expect(invitationRedirect({ name: "join", hash: "" })).toBeNull();
    expect(invitationRedirect({ name: "overview", hash: "#section" })).toBeNull();
    expect(resolveAccess({ fullPath: "/katil", requiresAuth: true, redirectIfAuthenticated: false }, false)).toBe("/login?next=%2Fkatil");
  });
});
