import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import { faultTypeLabel } from "../analysis/labels";

const dir = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const dashboardFiles = [
  ...["DashboardLayout.vue", "OverviewView.vue", "IncidentsView.vue", "ServiceDetailView.vue", "ExperimentsView.vue"].map((name) => dir(`./${name}`)),
  ...["dashboard", "shared"].flatMap((folder) =>
    readdirSync(dir(`../components/${folder}`)).filter((name) => name.endsWith(".vue")).map((name) => dir(`../components/${folder}/${name}`)),
  ),
];

// Operator-facing copy names the owl Sentinel; the brand mark "Sentinel<span>AI</span>" is the only "AI".
describe("dashboard copy", () => {
  it("never says AI, yapay zeka or Isolation Forest", () => {
    for (const file of dashboardFiles) {
      const template = readFileSync(file, "utf8").split("<template>")[1]?.split("</template>\n\n<style")[0] ?? "";
      const text = template.replace(/Sentinel<span>AI<\/span>/g, "Sentinel").replace(/aria-label="SentinelAI[^"]*"/g, "");
      expect(text, file).not.toMatch(/\bAI\b/);
      expect(text, file).not.toMatch(/yapay\s+zek/i);
      expect(text, file).not.toMatch(/Isolation Forest/i);
    }
  });

  it("keeps technical fault names in English", () => {
    expect(faultTypeLabel("error_burst")).toBe("Error burst");
    expect(faultTypeLabel("high_latency")).toBe("High latency");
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

// setup-simplification: "OpenTelemetry" only where technical readers look for it.
describe("plain setup wording", () => {
  const vueFiles = (folder: string): string[] =>
    readdirSync(dir(folder), { withFileTypes: true }).flatMap((entry) =>
      entry.isDirectory() ? vueFiles(`${folder}/${entry.name}`) : entry.name.endsWith(".vue") ? [`${folder}/${entry.name}`] : [],
    );

  it("names OpenTelemetry only in the connection FAQ and the Kurulum connection choices", () => {
    const allowed: Record<string, number> = { "../components/public/LandingPage.vue": 2, "./SetupView.vue": 2 };
    for (const file of vueFiles("..")) {
      const relative = file.startsWith("../views/") ? `./${file.slice("../views/".length)}` : file;
      const count = (readFileSync(dir(file), "utf8").match(/OpenTelemetry/g) ?? []).length;
      expect(count, relative).toBe(allowed[relative] ?? 0);
    }
  });
});
