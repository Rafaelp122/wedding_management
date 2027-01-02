import { describe, expect, it } from "vitest";
import { render, screen, waitFor, userEvent } from "@/test-utils";
import SchedulerPage from "@/features/scheduler/pages/SchedulerPage";
import { server } from "@/mocks/server";
import { createMockEvent, createMockWedding } from "@/test-data";
import { HttpResponse, http } from "msw";
import { toast } from "sonner";

describe("SchedulerPage", () => {
  it("shows loading state initially", () => {
    render(<SchedulerPage />);

    const skeletons = document.querySelectorAll("[class*='animate-pulse']");
    expect(skeletons.length).toBeGreaterThan(0);
  });

  it("renders header, filters and new event button after loading", async () => {
    render(<SchedulerPage />);

    expect(
      await screen.findByRole("heading", { name: "Cronograma Geral" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /novo evento/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: /filtrar por casamento/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: /filtrar por tipo de evento/i }),
    ).toBeInTheDocument();
  });

  it("shows compact pagination in table view when there are multiple pages", async () => {
    server.use(
      http.get("*/api/v1/scheduler/events/", () =>
        HttpResponse.json({
          items: [createMockEvent({ title: "Evento Paginado" })],
          count: 15,
        }),
      ),
    );
    render(<SchedulerPage />);

    expect(await screen.findByText("Evento Paginado")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Anterior" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Próximo" })).toBeInTheDocument();
  });

  it("allows toggling to calendar view with wide query", async () => {
    let calendarLimit: string | null = null;
    server.use(
      http.get("*/api/v1/scheduler/events/", ({ request }) => {
        const limit = new URL(request.url).searchParams.get("limit");
        if (limit === "200") {
          calendarLimit = limit;
        }
        return HttpResponse.json({ items: [], count: 0 });
      }),
    );

    render(<SchedulerPage />);
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: /calendário/i }));
    await waitFor(() => {
      expect(screen.getByText("Hoje")).toBeInTheDocument();
      expect(calendarLimit).toBe("200");
    });
  });

  it("shows the API error state while keeping page header visible", async () => {
    server.use(
      http.get("*/api/v1/scheduler/events/", () =>
        HttpResponse.json({ detail: "Falha" }, { status: 500 }),
      ),
    );

    render(<SchedulerPage />);

    expect(
      await screen.findByRole("heading", { name: "Cronograma Geral" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Falha")).toBeInTheDocument();
  });

  it("blocks creation when there are no weddings", async () => {
    server.use(
      http.get("*/api/v1/scheduler/events/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
      http.get("*/api/v1/weddings/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
    );
    const user = userEvent.setup();
    render(<SchedulerPage />);

    const newButtons = await screen.findAllByRole("button", {
      name: /novo evento/i,
    });
    await user.click(newButtons[0]);
    expect(toast.warning).toHaveBeenCalled();
    expect(
      screen.queryByRole("heading", { name: "Novo Evento" }),
    ).not.toBeInTheDocument();
  });

  it("opens edit and delete dialogs from table and edit dialog", async () => {
    const event = createMockEvent({
      uuid: "ev-del",
      title: "Evento selecionavel",
      start_time: new Date().toISOString(),
    });
    let deleted = false;
    server.use(
      http.get("*/api/v1/scheduler/events/", () =>
        HttpResponse.json({ items: [event], count: 1 }),
      ),
      http.get("*/api/v1/weddings/", () =>
        HttpResponse.json({ items: [createMockWedding()], count: 1 }),
      ),
      http.delete("*/api/v1/scheduler/events/ev-del/", () => {
        deleted = true;
        return new HttpResponse(null, { status: 204 });
      }),
    );
    const user = userEvent.setup();
    render(<SchedulerPage />);

    await user.click(await screen.findByText("Evento selecionavel"));
    expect(
      screen.getByRole("heading", { name: "Editar Evento" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /excluir evento/i }));
    expect(
      await screen.findByRole("heading", { name: "Excluir Evento" }),
    ).toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: "Deletar Permanentemente" }),
    );
    await waitFor(() => expect(deleted).toBe(true));
  });
});
