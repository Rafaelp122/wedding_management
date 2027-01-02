import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { SchedulerEventsTable } from "./SchedulerEventsTable";
import { createMockEvent } from "@/test-data";

describe("SchedulerEventsTable", () => {
  it("renders event rows with title, wedding name and formatted times", () => {
    const events = [
      createMockEvent({
        uuid: "ev-1",
        title: "Reunião com fornecedor",
        wedding_name: "João & Maria",
        start_time: "2025-06-15T10:00:00Z",
        end_time: "2025-06-15T12:00:00Z",
      }),
    ];
    render(<SchedulerEventsTable events={events} />);

    expect(screen.getByText("Reunião com fornecedor")).toBeInTheDocument();
    expect(screen.getByText("João & Maria")).toBeInTheDocument();
    expect(
      screen.getAllByText(/15\/06\/2025, \d{2}:\d{2}/).length,
    ).toBeGreaterThanOrEqual(1);
  });

  it("shows event type labels and raw fallback when unknown", () => {
    const events = [
      createMockEvent({ uuid: "ev-1", title: "Evento 1", event_type: "reuniao" }),
      createMockEvent({ uuid: "ev-2", title: "Evento 2", event_type: "pagamento" }),
      createMockEvent({ uuid: "ev-3", title: "Evento 3", event_type: "degustacao" }),
      createMockEvent({ uuid: "ev-4", title: "Evento 4", event_type: "MEETING" }),
    ];
    render(<SchedulerEventsTable events={events} />);

    expect(screen.getByText("Reunião")).toBeInTheDocument();
    expect(screen.getByText("Pagamento")).toBeInTheDocument();
    expect(screen.getByText("Degustação")).toBeInTheDocument();
    expect(screen.getByText("MEETING")).toBeInTheDocument();
  });

  it("shows human readable reminder duration or 'Sem lembrete'", () => {
    const events = [
      createMockEvent({
        uuid: "ev-1",
        title: "Evento com lembrete",
        reminder_enabled: true,
        reminder_minutes_before: 1440,
      }),
      createMockEvent({
        uuid: "ev-2",
        title: "Evento sem lembrete",
        reminder_enabled: false,
      }),
    ];
    render(<SchedulerEventsTable events={events} />);

    expect(screen.getByText("1 dia antes")).toBeInTheDocument();
    expect(screen.getByText("Sem lembrete")).toBeInTheDocument();
  });

  it("shows em dash when end_time is null and friendly wedding fallback", () => {
    const events = [
      createMockEvent({
        uuid: "ev-1",
        title: "Evento",
        wedding: "unknown-uuid",
        wedding_name: null,
        end_time: null,
      }),
    ];
    render(<SchedulerEventsTable events={events} />);

    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByText("Casamento vinculado")).toBeInTheDocument();
  });

  it("triggers onSelectEvent and hides delete for payment events", async () => {
    const onSelectEvent = vi.fn();
    const onDeleteEvent = vi.fn();
    const regularEvent = createMockEvent({
      uuid: "ev-1",
      title: "Visita ao Salão",
      event_type: "visita",
    });
    const paymentEvent = createMockEvent({
      uuid: "ev-2",
      title: "Parcela Buffet",
      event_type: "pagamento",
    });

    render(
      <SchedulerEventsTable
        events={[regularEvent, paymentEvent]}
        onSelectEvent={onSelectEvent}
        onDeleteEvent={onDeleteEvent}
      />,
    );

    const user = userEvent.setup();
    await user.click(screen.getByText("Visita ao Salão"));
    expect(onSelectEvent).toHaveBeenCalledWith(regularEvent);

    await user.click(
      screen.getByRole("button", { name: "Excluir Visita ao Salão" }),
    );
    expect(onDeleteEvent).toHaveBeenCalledWith(regularEvent);

    expect(
      screen.queryByRole("button", { name: "Excluir Parcela Buffet" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Ver detalhes de Parcela Buffet" }),
    ).toBeInTheDocument();
  });
});
