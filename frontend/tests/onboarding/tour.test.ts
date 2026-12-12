import { describe, expect, it } from "vitest";

import { setLocale, type Locale } from "../../src/i18n";
import { homeCopy } from "../../src/onboarding/home-copy";
import { markSeen, nextStep, previousStep, shouldAutoStart, TOUR_STEP_COUNT, tourSteps, TOUR_STORAGE_KEY } from "../../src/onboarding/tour";

const memory = () => {
  const map = new Map<string, string>();
  return { getItem: (key: string) => map.get(key) ?? null, setItem: (key: string, value: string) => { map.set(key, value); }, map };
};

describe("tour steps", () => {
  it("walks the sidebar in order and ends back on Ana sayfa", () => {
    for (const language of ["tr", "en"] as Locale[]) {
      setLocale(language);
      expect(tourSteps().map((step) => step.target)).toEqual(["home", "overview", "service", "incidents", "experiments", "home"]);
      expect(tourSteps()).toHaveLength(TOUR_STEP_COUNT);
    }
    setLocale("tr");
  });

  it("skips the experiments step outside the demo project", () => {
    expect(tourSteps(false).map((step) => step.target)).toEqual(["home", "overview", "service", "incidents", "home"]);
  });

  it("describes the current overview, not the removed rhythm strip", () => {
    for (const language of ["tr", "en"] as Locale[]) {
      setLocale(language);
      expect(tourSteps().map((step) => step.text).join(" ")).not.toMatch(/ritim|rhythm/i);
    }
    setLocale("tr");
  });

  it("moves forward and back within bounds and finishes after the last step", () => {
    expect(nextStep(0)).toBe(1);
    expect(nextStep(TOUR_STEP_COUNT - 1)).toBeNull();
    expect(previousStep(0)).toBe(0);
    expect(previousStep(3)).toBe(2);
  });
});

describe("seen flag", () => {
  it("starts once per browser and never again after finishing or skipping", () => {
    const storage = memory();
    expect(shouldAutoStart(storage)).toBe(true);
    markSeen(storage);
    expect(storage.map.get(TOUR_STORAGE_KEY)).toBe("1");
    expect(shouldAutoStart(storage)).toBe(false);
  });

  it("treats a broken storage as seen so the tour cannot loop", () => {
    const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
    expect(shouldAutoStart(broken)).toBe(false);
    expect(() => markSeen(broken)).not.toThrow();
    expect(shouldAutoStart(null)).toBe(false);
  });
});

describe.each(["tr", "en"] as Locale[])("home and tour copy (%s)", (language) => {
  const collect = () => {
    setLocale(language);
    const home = homeCopy();
    const steps = tourSteps();
    const all = [home.intro.say, home.intro.note, ...home.flow.flatMap((item) => [item.title, item.text]), ...home.screens.flatMap((item) => [item.title, item.shows, item.when]), ...home.terms.flatMap((item) => [item.term, item.text]), ...home.notes, ...steps.flatMap((step) => [step.title, step.text])];
    const titles = [...home.flow.map((item) => item.title), ...home.screens.map((item) => item.title), ...steps.map((step) => step.title)];
    setLocale("tr");
    return { all, titles };
  };

  it("never says AI, yapay zeka or Isolation Forest", () => {
    for (const text of collect().all) {
      expect(text).not.toMatch(/\bAI\b/);
      expect(text).not.toMatch(/yapay\s+zek/i);
      expect(text).not.toMatch(/Isolation Forest/i);
      expect(text).not.toContain(";");
    }
  });

  it("uses no question-form headings", () => {
    for (const title of collect().titles) expect(title).not.toMatch(/\?/);
  });
});
