import { describe, expect, it } from "vitest";

import {
  buildPlanningMetricsFromSummary,
  formatEventRange,
  getEventTypeLabel,
  getRecurrenceLabel,
} from "./planning-helpers";

describe("planning-helpers", () => {
  it("maps planning summary counts and percentage correctly", () => {
    expect(
      buildPlanningMetricsFromSummary({
        tasks_total: 10,
        tasks_pending: 6,
        tasks_completed: 4,
        tasks_overdue: 2,
        events_total: 8,
        events_upcoming: 5,
      }),
    ).toEqual({
      metrics: {
        completedCount: 4,
        totalCount: 10,
        progressPercentage: 40,
        overdueCount: 2,
        pendingCount: 6,
        upcomingEventsCount: 5,
      },
      chipCounts: {
        all: 10,
        pending: 6,
        overdue: 2,
        completed: 4,
      },
      eventsTotalCount: 8,
    });
  });

  it("handles empty summary gracefully", () => {
    expect(buildPlanningMetricsFromSummary(undefined).metrics.progressPercentage).toBe(0);
    expect(buildPlanningMetricsFromSummary(null).eventsTotalCount).toBe(0);
  });

  it("formats event labels, recurrence labels and date ranges", () => {
    expect(getEventTypeLabel("reuniao")).toBe("Reunião");
    expect(getEventTypeLabel("pagamento")).toBe("Pagamento");
    expect(getRecurrenceLabel("none")).toBe("Nenhuma");
    expect(getRecurrenceLabel("semanal")).toBe("Semanal");

    const range = formatEventRange("2026-09-20T14:00:00-03:00", "2026-09-20T15:00:00-03:00");
    expect(range).toContain("20");
    expect(range).toContain("–");
  });
});
