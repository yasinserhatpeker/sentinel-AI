import { describe, expect, it } from "vitest";
import { atClock, sinceClock } from "../../src/telemetry/clock-suffix";

describe("clock suffixes", () => {
  it("follows how the time is read aloud", () => {
    expect(atClock("13:45")).toBe("13:45’te");
    expect(atClock("13:30")).toBe("13:30’da");
    expect(atClock("09:21")).toBe("09:21’de");
    expect(atClock("10:40")).toBe("10:40’ta");
    expect(atClock("06:00")).toBe("06:00’da");
    expect(atClock("15:00")).toBe("15:00’te");
    expect(sinceClock("14:20")).toBe("14:20’den");
    expect(sinceClock("14:09")).toBe("14:09’dan");
    expect(sinceClock("14:03")).toBe("14:03’ten");
  });
});
