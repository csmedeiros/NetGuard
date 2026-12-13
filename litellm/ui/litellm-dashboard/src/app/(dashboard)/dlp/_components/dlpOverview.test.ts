import { describe, expect, it } from "vitest";
import { changeVersusPrevious, fillTrend, localDay, rangeDays } from "./dlpOverview";

describe("dlpOverview", () => {
  it("formats a local calendar day, not the UTC one", () => {
    expect(localDay(new Date(2026, 11, 9, 23, 30))).toBe("2026-12-09");
  });

  it("counts both ends of the period, across a month boundary", () => {
    expect(rangeDays("2026-11-30", "2026-12-30")).toBe(31);
    expect(rangeDays("2026-11-30", "2026-12-31")).toBe(32);
  });

  it("fills days without events with zero for every action", () => {
    const rows = fillTrend(
      [
        { day: "2026-12-09", action: "route", count: 3 },
        { day: "2026-12-11", action: "block", count: 2 },
      ],
      "2026-12-09",
      "2026-12-11",
    );

    expect(rows).toEqual([
      { date: "2026-12-09", block: 0, route: 3 },
      { date: "2026-12-10", block: 0, route: 0 },
      { date: "2026-12-11", block: 2, route: 0 },
    ]);
  });

  it("reports the change against the previous period, or nothing when it had no events", () => {
    expect(changeVersusPrevious(15, 10)).toBe(0.5);
    expect(changeVersusPrevious(5, 0)).toBeNull();
  });
});
