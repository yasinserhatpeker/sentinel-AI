import { afterEach, describe, expect, it } from "vitest";

import { setLocale } from "../../src/i18n";
import { canEditMember, describeAuditEntry, grantableRoles, invitationLink, teamMessage } from "../../src/workspace/team";

afterEach(() => setLocale("tr"));

describe("team helpers", () => {
  it("lets owners grant every role and admins all but owner", () => {
    expect(grantableRoles("owner")).toEqual(["owner", "admin", "operator", "viewer"]);
    expect(grantableRoles("superuser")).toContain("owner");
    expect(grantableRoles("admin")).toEqual(["admin", "operator", "viewer"]);
    expect(grantableRoles("operator")).toEqual([]);
    expect(grantableRoles("viewer")).toEqual([]);
  });

  it("keeps admins away from owners and themselves", () => {
    expect(canEditMember("admin", { role: "owner", is_self: false })).toBe(false);
    expect(canEditMember("admin", { role: "viewer", is_self: true })).toBe(false);
    expect(canEditMember("admin", { role: "operator", is_self: false })).toBe(true);
    expect(canEditMember("owner", { role: "owner", is_self: true })).toBe(true);
    expect(canEditMember("operator", { role: "viewer", is_self: false })).toBe(false);
  });

  it("puts the invitation token after the hash so it is never sent to a server", () => {
    expect(invitationLink("https://app.example", "sntinv_abc")).toBe("https://app.example/katil#sntinv_abc");
  });

  it("describes history lines in plain words in both languages", () => {
    const entry = { actor: "ada@acme.test", action: "member.role_changed", summary: { username: "bob@acme.test", from: "operator", to: "viewer" } };
    expect(describeAuditEntry(entry)).toBe("ada@acme.test bob@acme.test kişisinin rolünü Operatör yerine İzleyici yaptı");
    setLocale("en");
    expect(describeAuditEntry(entry)).toBe("ada@acme.test changed bob@acme.test's role from Operator to Viewer");
    expect(describeAuditEntry({ actor: null, action: "incident.status_changed", summary: { from: "open", to: "resolved" } }))
      .toBe('Someone marked an incident as "closed"');
    expect(describeAuditEntry({ actor: "x", action: "future.thing", summary: {} })).toBe("x made a change (future.thing)");
  });

  it("maps server codes to messages with a fallback", () => {
    expect(teamMessage("workspace_last_owner")).toContain("en az bir sahip");
    expect(teamMessage("unknown_code")).toBe("İşlem tamamlanamadı. Biraz sonra tekrar deneyin.");
  });
});
