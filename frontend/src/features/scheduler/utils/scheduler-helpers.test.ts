import { describe, expect, it } from "vitest";
import {
  formatReminderDuration,
  mapSchedulerSummary,
} from "./scheduler-helpers";
import type { SchedulerSummaryOut } from "@/api/generated/v1/models/schedulerSummaryOut";

describe("mapSchedulerSummary", () => {
  it("should return zeros when summary is null or undefined", () => {
    expect(mapSchedulerSummary(undefined)).toEqual({
      total: 0,
      upcoming: 0,
      withReminder: 0,
    });
    expect(mapSchedulerSummary(null)).toEqual({
      total: 0,
      upcoming: 0,
      withReminder: 0,
    });
  });

  it("should map SchedulerSummaryOut fields correctly", () => {
    const apiSummary: SchedulerSummaryOut = {
      total: 15,
      upcoming_7_days: 4,
      with_reminder: 6,
    };

    const result = mapSchedulerSummary(apiSummary);

    expect(result).toEqual({
      total: 15,
      upcoming: 4,
      withReminder: 6,
    });
  });
});

describe("formatReminderDuration", () => {
  it("formats zero, minutes, hours and days", () => {
    expect(formatReminderDuration(0)).toBe("No horário");
    expect(formatReminderDuration(30)).toBe("30 min antes");
    expect(formatReminderDuration(60)).toBe("1h antes");
    expect(formatReminderDuration(90)).toBe("1h 30min antes");
    expect(formatReminderDuration(1440)).toBe("1 dia antes");
    expect(formatReminderDuration(2880)).toBe("2 dias antes");
  });
});
