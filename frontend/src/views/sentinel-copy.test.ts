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
