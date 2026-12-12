import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const read = (file: string) => readFileSync(new URL(`../../src/${file}`, import.meta.url), "utf8");

describe("user review fixes", () => {
  it("keeps the closed incident panel hidden on narrow screens", () => {
    expect(read("components/dashboard/IncidentWorkspace.vue")).toContain(".incident-panel:not([open]) { display: none; }");
  });

  it("ends page fades on timers, so hidden tabs never keep old pages on screen", () => {
    for (const file of ["App.vue", "views/DashboardLayout.vue"]) {
      expect(read(file)).toContain('<Transition name="page" v-bind="pageFade">');
    }
    expect(read("composables/page-motion.ts")).toContain("css: false");
  });

  it("greets by name, never by the sign-in e-mail", () => {
    const home = read("views/HomeView.vue");
    expect(home).toContain("people.profile?.name");
    expect(home).not.toContain("`, ${session.username}`");
  });

  it("shows an empty state on Servisler when no service is watched", () => {
    const view = read("views/ServiceDetailView.vue");
    expect(view).toContain('v-if="noServices" class="dash-empty"');
    expect(view).toContain(":to=\"{ name: 'setup' }\"");
  });

  it("no longer mentions the removed system rhythm on the landing page", () => {
    expect(read("components/public/LandingPage.vue")).not.toMatch(/ritm|rhythm/i);
  });
});

describe("copy punctuation", () => {
  // Copy reads like plain sentences. A semicolon or a "Label: value" colon is split into two
  // sentences or reworded. Times (11:05), URLs and character lists are not copy.
  const files = import.meta.glob("../../src/**/*.{ts,vue}", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
  const strings = (source: string) => [...source.matchAll(/"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`/g)]
    .map((match) => (match[1] ?? match[2] ?? "").replace(/\$\{[^}]*\}/g, "X").replace(/\d{1,2}:\d{2}/g, "").replace(/https?:\/\/\S+/g, ""));

  it("has no semicolon or label colon inside dashboard sentences", () => {
    const offenders = Object.entries(files).flatMap(([file, source]) => {
      const copy = [...source.matchAll(/defineCopy(?:<[^>]*>)?\(\{[\s\S]*?\n\}\);/g)].map((match) => match[0]).join("\n");
      return strings(copy)
        .filter((text) => /[A-Za-zÇĞİÖŞÜçğıöşü]{2,} [A-Za-zÇĞİÖŞÜçğıöşü]{2,}/.test(text))
        .filter((text) => /[a-zçğıöşü]; [A-Za-zÇĞİÖŞÜçğıöşü]|^[A-ZÇĞİÖŞÜ][^:]{0,40}[a-zçğıöşü]: [A-Za-zÇĞİÖŞÜçğıöşüX]/.test(text))
        .map((text) => `${file}: ${text}`);
    });
    expect(offenders).toEqual([]);
  });
});
