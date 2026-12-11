import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const source = readFileSync(fileURLToPath(new URL("../../../src/components/dashboard/IncidentWorkspace.vue", import.meta.url)), "utf8");
const template = source.split("<template>")[1]?.split("</template>\n\n<style")[0] ?? "";

describe("outdated suggestion notice", () => {
  it("shows above the steps only for a stale complete suggestion, next to the review-again action", () => {
    const notice = template.indexOf('v-if="suggestion?.outdated"');
    expect(notice).toBeGreaterThan(template.indexOf('<template v-else-if="result">'));
    expect(notice).toBeLessThan(template.indexOf("<StepReveal"));
    expect(template).toContain("analysis?.status === 'complete' ? copy().again");
  });

  it("is written in both languages without semicolons", () => {
    const lines = source.split("\n").filter((line) => line.trim().startsWith("outdated:"));
    expect(lines).toHaveLength(2);
    expect(lines[0]).toContain("Bu öneri yazıldıktan sonra olay büyüdü.");
    expect(lines[1]).toContain("The incident grew after this suggestion was written.");
    for (const line of lines) expect(line.split('"')[1]).not.toContain(";");
  });
});
