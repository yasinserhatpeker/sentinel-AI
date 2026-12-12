import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import { faultTypeLabel } from "../../src/experiments/labels";
import { setLocale } from "../../src/i18n";

// The source folder this test reads from (tests mirror the src/ layout).
const SOURCE_DIR = new URL("../../src/views/", import.meta.url);

const dir = (path: string) => fileURLToPath(new URL(path, SOURCE_DIR));
const dashboardFiles = [
  ...["DashboardLayout.vue", "OverviewView.vue", "IncidentsView.vue", "ServiceDetailView.vue", "ExperimentsView.vue"].map((name) => dir(`./${name}`)),
  ...["dashboard", "shared"].flatMap((folder) =>
    readdirSync(dir(`../components/${folder}`)).filter((name) => name.endsWith(".vue")).map((name) => dir(`../components/${folder}/${name}`)),
  ),
];

// Operator-facing copy names the product Sentinel; the wordmark "SentinelAI" is the only "AI".
describe("dashboard copy", () => {
  it("never says AI, yapay zeka or Isolation Forest", () => {
    for (const file of dashboardFiles) {
      const template = readFileSync(file, "utf8").split("<template>")[1]?.split("</template>\n\n<style")[0] ?? "";
      const text = template.replace(/<span class="wordmark">SentinelAI<\/span>/g, "Sentinel").replace(/aria-label="SentinelAI[^"]*"/g, "");
      expect(text, file).not.toMatch(/\bAI\b/);
      expect(text, file).not.toMatch(/yapay\s+zek/i);
      expect(text, file).not.toMatch(/Isolation Forest/i);
    }
  });

  it("names faults in the reader's language", () => {
    setLocale("tr");
    expect(faultTypeLabel("error_burst")).toBe("Hata patlaması");
    expect(faultTypeLabel("high_latency")).toBe("Yüksek gecikme");
    setLocale("en");
    expect(faultTypeLabel("error_burst")).toBe("Error burst");
    expect(faultTypeLabel("high_latency")).toBe("High latency");
    setLocale("tr");
  });
});

describe("landing plans", () => {
  it("show project limits and no prices", () => {
    const source = readFileSync(dir("../components/public/LandingPage.vue"), "utf8");
    expect(source).not.toMatch(/₺|\$0|\bprice:|\bperiod:/);
    for (const feature of ['"1 proje"', '"5 proje"', '"Proje sayısına göre fiyatlandırma"', '"Sınırsız servis"', '"1 project"', '"5 projects"', '"Priced by project count"', '"Unlimited services"']) expect(source).toContain(feature);
    for (const limit of ["servise kadar", "Up to 3 services", "three services", "Üç servis"]) expect(source).not.toContain(limit);
  });
});

// setup-simplification: "OpenTelemetry" only where technical readers look for it (each count covers Turkish and English).
describe("plain setup wording", () => {
  const vueFiles = (folder: string): string[] =>
    readdirSync(dir(folder), { withFileTypes: true }).flatMap((entry) =>
      entry.isDirectory() ? vueFiles(`${folder}/${entry.name}`) : entry.name.endsWith(".vue") ? [`${folder}/${entry.name}`] : [],
    );

  // landing-enterprise-redesign: the landing page also names it in the fact strip, the
  // Enterprise plan's single sign-on line stays OpenID Connect, and the integrations list.
  it("names OpenTelemetry only on the landing page and the Kurulum connection choices", () => {
    const allowed: Record<string, number> = { "../components/public/LandingPage.vue": 5, "./SetupView.vue": 4 };
    for (const file of vueFiles("..")) {
      const relative = file.startsWith("../views/") ? `./${file.slice("../views/".length)}` : file;
      const count = (readFileSync(dir(file), "utf8").match(/OpenTelemetry/g) ?? []).length;
      expect(count, relative).toBe(allowed[relative] ?? 0);
    }
  });
});

// dashboard-language: English copy follows the same rules as Turkish.
describe("public English copy", () => {
  const englishBlock = (file: string) => {
    const source = readFileSync(dir(file), "utf8");
    const start = source.indexOf("  en: ");
    return source.slice(start, source.indexOf("\n} as const;", start));
  };
  const strings = (block: string) => [...block.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((match) => match[1]!);
  const files = ["../components/public/LandingPage.vue", "../components/public/SignupPage.vue"];

  it("has no semicolons, AI claims or British spellings", () => {
    for (const file of files) {
      for (const text of strings(englishBlock(file))) {
        expect(text, file).not.toContain(";");
        expect(text.replace(/SentinelAI/g, ""), file).not.toMatch(/\bAI\b|artificial intelligence|Isolation Forest/i);
        expect(text, file).not.toMatch(/organis|colour|behaviour|analys(e|ing)\b|favour/i);
      }
    }
  });

  it("writes headings as statements in both languages", () => {
    const source = readFileSync(dir("../components/public/LandingPage.vue"), "utf8");
    const headings = [...source.matchAll(/\b(\w*[Tt]itle|faqMore): "([^"]*)"/g)].map((match) => match[2]!);
    expect(headings.length).toBeGreaterThan(10);
    for (const heading of headings) expect(heading).not.toMatch(/\?\s*$/);
  });
});
