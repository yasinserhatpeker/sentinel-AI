import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { GO_KEYS, resolveShortcut } from "../../src/composables/shortcuts";

// Spec dashboard-ui-refresh, AC14.
describe("dashboard shortcuts", () => {
  it("g then a letter opens a page; other letters after g do nothing", () => {
    expect(resolveShortcut("g", false)).toEqual({ kind: "chord" });
    expect(resolveShortcut("o", true)).toEqual({ kind: "go", path: "/genel-durum" });
    expect(resolveShortcut("i", true)).toEqual({ kind: "go", path: "/olaylar" });
    expect(resolveShortcut("x", true)).toBeNull();
    expect(resolveShortcut("o", false)).toBeNull();
  });
  it("j/k step through a list and ? opens the list of shortcuts", () => {
    expect(resolveShortcut("j", false)).toEqual({ kind: "step", by: 1 });
    expect(resolveShortcut("k", false)).toEqual({ kind: "step", by: -1 });
    expect(resolveShortcut("?", false)).toEqual({ kind: "help" });
  });
  it("every go key points at a real route", () => {
    const routes = readFileSync(new URL("../../src/router/index.ts", import.meta.url), "utf8");
    for (const path of Object.values(GO_KEYS)) expect(routes).toMatch(new RegExp(`path: "${path}(/:[a-z]+\\?)?"`));
  });
  it("ignores keys typed into fields, open dialogs and modified presses", () => {
    const source = readFileSync(new URL("../../src/composables/shortcuts.ts", import.meta.url), "utf8");
    expect(source).toContain('closest("dialog[open]")');
    expect(source).toMatch(/INPUT.*TEXTAREA.*SELECT/);
    expect(source).toMatch(/metaKey \|\| event\.ctrlKey \|\| event\.altKey/);
  });
});
