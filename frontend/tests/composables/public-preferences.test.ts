import { describe, expect, it } from "vitest";

import { applyDashboardTheme, initialTheme } from "../../src/composables/public-preferences";

function root() {
  const classes = new Set<string>();
  return {
    classes,
    classList: { toggle: (name: string, on: boolean) => { if (on) classes.add(name); else classes.delete(name); return on; } } as unknown as DOMTokenList,
  };
}

describe("initialTheme", () => {
  it("keeps a saved choice", () => {
    expect(initialTheme("dark", false)).toBe("dark");
    expect(initialTheme("light", true)).toBe("light");
  });

  it("follows the operating system on a first visit", () => {
    expect(initialTheme(null, true)).toBe("dark");
    expect(initialTheme(null, false)).toBe("light");
    expect(initialTheme("sepia", true)).toBe("dark");
  });
});

describe("applyDashboardTheme", () => {
  it("sets dark on the root only while the dashboard is mounted", () => {
    const html = root();
    applyDashboardTheme(html, "dark", true);
    expect(html.classes.has("dark")).toBe(true);
    applyDashboardTheme(html, "light", true);
    expect(html.classes.has("dark")).toBe(false);
    applyDashboardTheme(html, "dark", true);
    applyDashboardTheme(html, "dark", false);
    expect(html.classes.has("dark")).toBe(false);
  });
});
