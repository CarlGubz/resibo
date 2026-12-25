import { describe, expect, it } from "vitest";
import { elapsed, money, monthName, monthOf, shiftMonth, shortDate } from "./format";

describe("months", () => {
  it("steps across the end of a year", () => {
    expect(shiftMonth("2026-12", 1)).toBe("2027-01");
    expect(shiftMonth("2026-01", -1)).toBe("2025-12");
  });
  it("uses the local calendar", () => {
    expect(monthOf(new Date(2026, 11, 31, 23, 59))).toBe("2026-12");
    expect(monthName("2026-12")).toBe("December 2026");
    expect(shortDate("2026-12-01")).toBe("Dec 1");
  });
});

it("formats money", () => {
  expect(money("1234.5", "PHP")).toBe("₱1,234.50");
});

it("picks a readable unit for elapsed time", () => {
  const start = "2026-12-05T00:00:00Z";
  expect(elapsed(start, "2026-12-05T00:00:01.6Z")).toBe("1.6 s");
  expect(elapsed(start, "2026-12-05T00:03:00Z")).toBe("3 min");
  expect(elapsed(start, "2026-12-05T02:00:00Z")).toBe("2 h");
});
