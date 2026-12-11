import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it } from "vitest";

import { detectionNotice } from "../../src/incidents/detection-notice";
import { experimentOutcome } from "../../src/experiments/experiment-flow";
import { greetingFor } from "../../src/onboarding/greeting";
import { homeCopy } from "../../src/onboarding/home-copy";
import { incidentShortTitle, incidentTabs, statusLabel } from "../../src/incidents/sentinel-finding";
import { spreadLayout } from "../../src/incidents/spread-layout";
import { overviewContext, serviceSentence } from "../../src/incidents/sentinel-voice";
import { tourSteps } from "../../src/onboarding/tour";
import type { IncidentSummary } from "../../src/incidents/types";
import { chartState } from "../../src/telemetry/chart-state";
import { owlStatus } from "../../src/telemetry/owl-status";
import { serviceGlyph, serviceNote } from "../../src/telemetry/service-view";
import type { OverviewService, SystemOverviewResponse } from "../../src/telemetry/types";
import { projectLimitOffer, projectMessage, projectUsageLabel, signupMessage } from "../../src/workspace/plan";
import { defineCopy, intlLocale, locale, setLocale } from "../../src/i18n/index";
import { navLabels } from "../../src/i18n/nav";

const TURKISH = /[çğıöşüÇĞİÖŞÜ]/;

afterEach(() => setLocale("tr"));

describe("locale", () => {
  it("defaults to Turkish and switches every copy reader at once", () => {
    const copy = defineCopy({ tr: { hello: "Merhaba" }, en: { hello: "Hello" } });
    expect(locale.value).toBe("tr");
    expect(copy().hello).toBe("Merhaba");
    expect(intlLocale()).toBe("tr-TR");
    setLocale("en");
    expect(copy().hello).toBe("Hello");
    expect(intlLocale()).toBe("en-US");
  });
});

describe("English dashboard copy", () => {
  const service = (name: string, status: OverviewService["status"]) => ({ service: name, status, last_window: null, error_rate_percent: null }) as unknown as OverviewService;
  const overview = (services: OverviewService[], open_incidents = 0) => ({ services, open_incidents }) as SystemOverviewResponse;
  const incident = { id: "i1", status: "open", severity: "critical", root_service: "orders-api", services: ["orders-api", "payments-api"] } as unknown as IncidentSummary;

  /** Every sentence a helper can build, read in English, carries no Turkish letters. */
  function englishSentences(): string[] {
    setLocale("en");
    const home = homeCopy();
    return [
      ...Object.values(navLabels()),
      ...home.flow.flatMap((item) => [item.title, item.text]), home.intro.say, home.intro.note,
      ...tourSteps().flatMap((step) => [step.title, step.text]),
      greetingFor(new Date(2026, 0, 1, 9)), greetingFor(new Date(2026, 0, 1, 14)), greetingFor(new Date(2026, 0, 1, 21)),
      owlStatus({ overview: null, loading: true, error: "" }).sentence,
      owlStatus({ overview: overview([service("a", "healthy"), service("b", "healthy")]), loading: false, error: "" }).sentence,
      owlStatus({ overview: overview([service("orders-api", "degraded"), service("b", "healthy")], 2), loading: false, error: "" }).sentence,
      owlStatus({ overview: overview([service("a", "healthy"), service("b", "unknown")]), loading: false, error: "" }).sentence,
      overviewContext({ degraded: 1, silent: 1, total: 4, deviations: 3 }),
      serviceSentence({ status: "degraded", flagged: 2, rangeLabel: "Over the last hour" }),
      serviceGlyph("degraded").label, serviceNote(service("a", "healthy"), false),
      incidentShortTitle(incident), statusLabel("investigating"), ...incidentTabs().map((tab) => tab.label),
      spreadLayout(["orders-api", "payments-api"], "orders-api", [], {}).sentence,
      chartState([{ time: 0, value: 5 }], { low: 1, high: 2 }).label,
      experimentOutcome([{ detection_delay_seconds: 120 } as never]) ?? "",
      projectUsageLabel({ project_count: 1, project_limit: 1 }), projectLimitOffer("free").message, projectMessage("x"),
      signupMessage("signup_email_taken"),
      detectionNotice({ id: "f", service: "orders-api", started_at: "2026-01-01T10:00:00Z" } as never, [{ is_anomaly: true, service: "orders-api", window_start: "2026-01-01T10:01:00Z" } as never], [])?.text ?? "",
    ];
  }

  it("has no Turkish letters in any helper sentence", () => {
    const sentences = englishSentences();
    expect(sentences.length).toBeGreaterThan(30);
    for (const sentence of sentences) {
      expect(sentence, sentence).not.toMatch(TURKISH);
      expect(sentence, sentence).not.toContain(";");
      expect(sentence.replace(/SentinelAI/g, ""), sentence).not.toMatch(/\bAI\b|artificial intelligence|Isolation Forest/i);
    }
  });

  it("reads naturally in the shapes that change with numbers", () => {
    setLocale("en");
    expect(owlStatus({ overview: overview([service("orders-api", "degraded"), service("b", "healthy")], 1), loading: false, error: "" }).sentence)
      .toBe("1 open incident is waiting for you, and orders-api is still deviating.");
    expect(spreadLayout(["a", "b", "c"], "a", [], {}).sentence).toBe("The deviation started in a and spread to b and c.");
    expect(projectUsageLabel({ project_count: 3, project_limit: null })).toBe("3 projects");
  });
});

// Dashboard code keeps user-facing Turkish only inside `tr` copy blocks, so a switch to English leaves nothing behind.
describe("no hard-coded Turkish in dashboard code", () => {
  const root = fileURLToPath(new URL("../../src/", import.meta.url));
  const skip = [/\.test\.ts$/, /components\/public\//, /views\/LoginView\.vue$/, /telemetry\/clock-suffix\.ts$/, /\/i18n\//, /composables\/public-preferences\.ts$/];
  // Names written in their own language on purpose, and the setup note that holds inline code in each language.
  const allowed = [/v-if="locale === 'tr'" class="setup-note"/, /^\s*languages: \{ tr: "Türkçe", en: "English" \},$/];
  const files: string[] = [];
  const walk = (dir: string) => {
    for (const name of readdirSync(dir)) {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) walk(path);
      else if (/\.(ts|vue)$/.test(path) && !skip.some((rule) => rule.test(path))) files.push(path);
    }
  };
  walk(root);

  const strip = (source: string) => source
    .replace(/<style[\s\S]*$/, "")
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/(^|[^:"'`])\/\/.*$/gm, "$1")
    .replace(/^(\s*)tr: [[{][\s\S]*?^\1en: /gm, "$1en: ")
    .replace(/tr: \{[^\n]*?\}, en: /g, "en: ");

  it("finds every Turkish string inside a copy block", () => {
    expect(files.length).toBeGreaterThan(40);
    const leftovers = files.flatMap((file) => strip(readFileSync(file, "utf8")).split("\n")
      .filter((line) => TURKISH.test(line) && !allowed.some((rule) => rule.test(line)))
      .map((line) => `${file.slice(root.length)}: ${line.trim()}`));
    expect(leftovers).toEqual([]);
  });
});

describe("percentages", () => {
  it("follow the reader's language", async () => {
    const { formatPercent, setLocale } = await import("../../src/i18n/index");
    setLocale("tr");
    expect(formatPercent(5.5)).toBe("%5,5");
    setLocale("en");
    expect(formatPercent(5.5)).toBe("5.5%");
    setLocale("tr");
  });
});
