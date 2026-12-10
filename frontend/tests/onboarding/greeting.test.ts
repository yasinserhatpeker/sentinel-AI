import { describe, expect, it } from "vitest";

import { greetingFor, MOTION_STORAGE_KEY, readReducedMotion, writeReducedMotion } from "../../src/onboarding/greeting";

const at = (hour: number, minute = 0) => new Date(2026, 11, 4, hour, minute);

describe("greetingFor", () => {
  it("uses the agreed local-time boundaries", () => {
    expect(greetingFor(at(4, 59))).toBe("İyi akşamlar");
    expect(greetingFor(at(5))).toBe("Günaydın");
    expect(greetingFor(at(11, 59))).toBe("Günaydın");
    expect(greetingFor(at(12))).toBe("Tünaydın");
    expect(greetingFor(at(17, 59))).toBe("Tünaydın");
    expect(greetingFor(at(18))).toBe("İyi akşamlar");
    expect(greetingFor(at(0))).toBe("İyi akşamlar");
  });
});

describe("reduced motion flag", () => {
  it("round-trips through storage and defaults to off", () => {
    const map = new Map<string, string>();
    const storage = { getItem: (k: string) => map.get(k) ?? null, setItem: (k: string, v: string) => void map.set(k, v) };
    expect(readReducedMotion(storage)).toBe(false);
    writeReducedMotion(storage, true);
    expect(map.get(MOTION_STORAGE_KEY)).toBe("1");
    expect(readReducedMotion(storage)).toBe(true);
    writeReducedMotion(storage, false);
    expect(readReducedMotion(storage)).toBe(false);
  });

  it("treats storage errors as off and never throws", () => {
    const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
    expect(readReducedMotion(broken)).toBe(false);
    expect(() => writeReducedMotion(broken, true)).not.toThrow();
    expect(readReducedMotion(null)).toBe(false);
  });
});
