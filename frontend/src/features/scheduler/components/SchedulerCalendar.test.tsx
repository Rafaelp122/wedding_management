import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { SchedulerCalendar } from "./SchedulerCalendar";
import { createMockEvent } from "@/test-data";
import type { EventOut } from "@/api/generated/v1/models/eventOut";

describe("SchedulerCalendar", () => {
  const mockEvents: EventOut[] = [
    createMockEvent({
      uuid: "ev-1",
      title: "Reunião com Buffet",
      event_type: "reuniao",
      start_time: "2026-06-15T09:00:00Z",
    }),
  ];

  const onSelectEvent = vi.fn();
  const onSelectSlot = vi.fn();

  it("renders without crashing and shows legend with read-only payment note", () => {
    render(
      <SchedulerCalendar
        events={mockEvents}
        onSelectEvent={onSelectEvent}
        onSelectSlot={onSelectSlot}
      />,
    );

    expect(screen.getByText("Mês")).toBeInTheDocument();
    expect(screen.getByText("Hoje")).toBeInTheDocument();
    expect(screen.getByText("Pagamento (somente leitura)")).toBeInTheDocument();
  });

  it("renders without errors when no events provided", () => {
    render(
      <SchedulerCalendar
        events={[]}
        onSelectEvent={onSelectEvent}
        onSelectSlot={onSelectSlot}
      />,
    );

    expect(screen.getByText("Mês")).toBeInTheDocument();
  });

  it("changes calendar views and navigates dates", async () => {
    const user = userEvent.setup();
    render(
      <SchedulerCalendar
        events={[]}
        onSelectEvent={onSelectEvent}
        onSelectSlot={onSelectSlot}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Semana" }));
    expect(screen.getByRole("button", { name: "Semana" })).toHaveClass("rbc-active");

    await user.click(screen.getByRole("button", { name: "Agenda" }));
    expect(screen.getByRole("button", { name: "Agenda" })).toHaveClass("rbc-active");

    const toolbarLabel = document.querySelector(".rbc-toolbar-label");
    expect(toolbarLabel).not.toBeNull();
    const initialPeriod = toolbarLabel?.textContent;

    await user.click(screen.getByRole("button", { name: "Próximo" }));
    expect(toolbarLabel).not.toHaveTextContent(initialPeriod ?? "");

    await user.click(screen.getByRole("button", { name: "Anterior" }));
    expect(toolbarLabel).toHaveTextContent(initialPeriod ?? "");
  });

  it("renders friendly fallback label when wedding_name is missing", async () => {
    const user = userEvent.setup();
    const currentEvent = createMockEvent({
      uuid: "current-event",
      wedding: "wedding-without-label",
      wedding_name: null,
      title: "Evento de hoje",
      start_time: new Date().toISOString(),
      end_time: undefined,
      location: null,
      event_type: "tipo-desconhecido",
    });
    const selectEvent = vi.fn();

    render(
      <SchedulerCalendar
        events={[currentEvent]}
        onSelectEvent={selectEvent}
        onSelectSlot={onSelectSlot}
      />,
    );

    await user.click(screen.getByText(/Evento de hoje \(Casamento\)/));
    expect(selectEvent).toHaveBeenCalledWith(currentEvent);
  });

  it("renders event using event.wedding_name when available", async () => {
    const user = userEvent.setup();
    const eventWithName = createMockEvent({
      uuid: "event-with-name",
      wedding: "wedding-xyz",
      wedding_name: "Ana & Carlos",
      title: "Degustação",
      start_time: new Date().toISOString(),
    });
    const selectEvent = vi.fn();

    render(
      <SchedulerCalendar
        events={[eventWithName]}
        onSelectEvent={selectEvent}
        onSelectSlot={onSelectSlot}
      />,
    );

    await user.click(screen.getByText(/Degustação \(Ana & Carlos\)/));
    expect(selectEvent).toHaveBeenCalledWith(eventWithName);
  });
});
