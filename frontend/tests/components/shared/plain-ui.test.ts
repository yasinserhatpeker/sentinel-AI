import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const SRC = fileURLToPath(new URL("../../../src/", import.meta.url));

function sourceFiles(dir: string, extensions: string[]): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sourceFiles(path, extensions);
    return extensions.some((extension) => path.endsWith(extension)) && !path.includes(".test.") ? [path] : [];
  });
}
const vueFiles = (dir: string) => sourceFiles(dir, [".vue"]);

// Words that read as internals to an end user, checked only inside quoted copy.
const INTERNAL_WORDS = /["`'][^"`'\n]*(\byerel\b|\blocal (environment|service|demo)|p10–p90|pencere|two windows|5xx|SentinelAI (noticed|sapmayı|birikmeyi|hata|yükteki))[^"`'\n]*["`']/i;

// End users meet Sentinel, not the detector behind it: record IDs, model versions,
// detector names and raw event codes stay out of rendered text.
const TECHNICAL_TEXT = [
  /\{\{[^}]*\.(evidence_id|trace_id|model_version|detector_version|configuration_version|detector_type|event_code|correlation_rule)\s*\}\}/,
  /isolation[ _]forest/i,
  /median\/mad|static threshold/i,
];

describe("plain end-user text", () => {
  it("never renders record IDs, model versions or detector names", () => {
    const offenders = vueFiles(SRC).flatMap((path) => {
      const template = readFileSync(path, "utf8").split("<template>").slice(1).join("<template>");
      return TECHNICAL_TEXT.filter((pattern) => pattern.test(template)).map((pattern) => `${path.replace(SRC, "")}: ${pattern}`);
    });
    expect(offenders).toEqual([]);
  });

  it("keeps developer words out of dashboard and landing copy", () => {
    const offenders = sourceFiles(SRC, [".vue", ".ts"]).flatMap((path) => {
      const match = readFileSync(path, "utf8").match(INTERNAL_WORDS);
      return match ? [`${path.replace(SRC, "")}: ${match[0]}`] : [];
    });
    expect(offenders).toEqual([]);
  });

  it("shows unknown metrics and links as nothing rather than raw keys", () => {
    const source = readFileSync(join(SRC, "components/dashboard/EvidenceTable.vue"), "utf8");
    expect(source).not.toMatch(/\?\? name\b/);
    expect(source).not.toMatch(/\?\? item\.correlation_rule/);
    expect(source).toContain("first_anomaly:");
  });
});
