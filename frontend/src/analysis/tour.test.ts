import { describe, expect, it } from "vitest";

import { HOME_FLOW, HOME_INTRO, HOME_NOTES, HOME_SCREENS, HOME_TERMS } from "./home-copy";
import { markSeen, nextStep, previousStep, shouldAutoStart, TOUR_STEPS, TOUR_STORAGE_KEY } from "./tour";

const memory = () => {
  const map = new Map<string, string>();
  return { getItem: (key: string) => map.get(key) ?? null, setItem: (key: string, value: string) => { map.set(key, value); }, map };
};

describe("tour steps", () => {
  it("walks the sidebar in order and ends back on Ana sayfa", () => {
    expect(TOUR_STEPS.map((step) => step.target)).toEqual(["home", "overview", "service", "incidents", "experiments", "home"]);
  });

  it("moves forward and back within bounds and finishes after the last step", () => {
    expect(nextStep(0)).toBe(1);
    expect(nextStep(TOUR_STEPS.length - 1)).toBeNull();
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

describe("home and tour copy", () => {
  const all = [HOME_INTRO.say, HOME_INTRO.note, ...HOME_FLOW.flatMap((item) => [item.title, item.text]), ...HOME_SCREENS.flatMap((item) => [item.title, item.shows, item.when]), ...HOME_TERMS.flatMap((item) => [item.term, item.text]), ...HOME_NOTES, ...TOUR_STEPS.flatMap((step) => [step.title, step.text])];
  it("never says AI, yapay zeka or Isolation Forest", () => {
    for (const text of all) {
      expect(text).not.toMatch(/\bAI\b/);
      expect(text).not.toMatch(/yapay\s+zek/i);
      expect(text).not.toMatch(/Isolation Forest/i);
    }
  });

  it("uses no question-form headings", () => {
    for (const title of [...HOME_FLOW.map((item) => item.title), ...HOME_SCREENS.map((item) => item.title), ...TOUR_STEPS.map((step) => step.title)]) expect(title).not.toMatch(/\?/);
  });
});
