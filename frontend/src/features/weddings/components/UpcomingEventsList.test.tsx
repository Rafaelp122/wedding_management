import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { UpcomingEventsList } from "./UpcomingEventsList";

describe("UpcomingEventsList", () => {
  it("renders nothing when events list is empty", () => {
    render(<UpcomingEventsList events={[]} />);

    expect(screen.queryByText("Degustação Principal")).not.toBeInTheDocument();
  });

  it("renders event title, translated type, location and triggers click callback", async () => {
    const onEventClick = vi.fn();
    render(
      <UpcomingEventsList
        events={[
          {
            uuid: "ev-1",
            title: "Degustação Principal",
            start_time: "2027-02-10T15:00:00Z",
            event_type: "degustacao",
            location: "Buffet Jardim",
          },
          {
            uuid: "ev-2",
            title: "Alinhamento Final",
            start_time: "2027-02-15T18:00:00Z",
            event_type: "reuniao",
            location: "",
          },
        ]}
        onEventClick={onEventClick}
      />,
    );

    expect(screen.getByText("Degustação Principal")).toBeInTheDocument();
    expect(screen.getByText("Degustação")).toBeInTheDocument();
    expect(screen.getByText("Buffet Jardim")).toBeInTheDocument();
    expect(screen.getByText("Alinhamento Final")).toBeInTheDocument();
    expect(screen.getByText("Reunião")).toBeInTheDocument();

    await userEvent.click(
      screen.getByRole("button", { name: /degustação principal/i }),
    );
    expect(onEventClick).toHaveBeenCalledWith("ev-1");
  });

  it("renders static rows when onEventClick is not provided", () => {
    render(
      <UpcomingEventsList
        events={[
          {
            uuid: "ev-1",
            title: "Visita ao Salão",
            start_time: "2027-02-10T15:00:00Z",
            event_type: "visita",
            location: "Fazenda Sol",
          },
        ]}
      />,
    );

    expect(screen.getByText("Visita ao Salão")).toBeInTheDocument();
    expect(screen.getByText("Visita Técnica")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
