import { describe, expect, it } from "vitest";
import { CalendarClock, ListChecks } from "lucide-react";

import { render, screen } from "@/test-utils";
import { TabSummaryBar } from "./TabSummaryBar";

describe("TabSummaryBar", () => {
  it("renders summary items with progress, subtitle and actions", () => {
    render(
      <TabSummaryBar
        items={[
          {
            id: "checklist",
            label: "Checklist",
            value: "5/10",
            subtitle: "50%",
            progress: 50,
            icon: ListChecks,
          },
          {
            id: "overdue",
            label: "Atrasadas",
            value: 2,
            tone: "destructive",
          },
          {
            id: "events",
            label: "Próximos Eventos",
            value: 4,
            icon: CalendarClock,
          },
        ]}
        actions={<button type="button">Nova Tarefa</button>}
        mobileJumpLinks={<a href="#checklist">Ir para Checklist</a>}
      />,
    );

    expect(screen.getByText("Checklist")).toBeInTheDocument();
    expect(screen.getByText("5/10")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: /checklist: 50%/i })).toBeInTheDocument();
    expect(screen.getByText("Atrasadas")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /nova tarefa/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /ir para checklist/i })).toBeInTheDocument();
  });
});
