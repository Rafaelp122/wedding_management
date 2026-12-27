import { describe, expect, it, vi } from "vitest";
vi.unmock("@/features/scheduler/components/planning/PlanningView");

import { http, HttpResponse } from "msw";
import { server } from "@/mocks/server";
import { render, screen, userEvent, waitFor } from "@/test-utils";
import { WeddingPlanningTab } from "./PlanningView";

const mockTasksPage1 = [
  {
    uuid: "task-1",
    company_id: "c-1",
    wedding: "w-1",
    title: "Confirmar local",
    description: "Checar alvará",
    due_date: "2026-12-10",
    priority: "HIGH",
    is_completed: false,
    completed_at: null,
    is_overdue: true,
    days_overdue: 5,
  },
  {
    uuid: "task-2",
    company_id: "c-1",
    wedding: "w-1",
    title: "Escolher convites",
    description: "",
    due_date: "2027-02-01",
    priority: "MEDIUM",
    is_completed: true,
    completed_at: "2026-12-01T12:00:00Z",
    is_overdue: false,
    days_overdue: 0,
  },
];

const mockTasksPage2 = [
  {
    uuid: "task-7",
    company_id: "c-1",
    wedding: "w-1",
    title: "Tarefa da Página 2",
    description: "",
    due_date: "2027-03-01",
    priority: "LOW",
    is_completed: false,
    completed_at: null,
    is_overdue: false,
    days_overdue: 0,
  },
];

const mockEvents = [
  {
    uuid: "evt-1",
    company_id: "c-1",
    wedding: "w-1",
    title: "Reunião com Buffet",
    location: "Espaço Jardim",
    description: "",
    event_type: "reuniao",
    start_time: "2027-01-10T14:00:00Z",
    end_time: "2027-01-10T15:00:00Z",
    recurrence_rule: "semanal",
    reminder_enabled: true,
    reminder_minutes_before: 60,
  },
  {
    uuid: "evt-2",
    company_id: "c-1",
    wedding: "w-1",
    title: "Pagamento: Buffet - Parcela 1/3",
    location: "",
    description: "Valor: R$ 1000.00",
    event_type: "pagamento",
    start_time: "2027-01-15T09:00:00Z",
    end_time: null,
    recurrence_rule: "none",
    reminder_enabled: false,
    reminder_minutes_before: 60,
  },
];

const defaultSummary = {
  tasks_total: 7,
  tasks_pending: 5,
  tasks_completed: 2,
  tasks_overdue: 1,
  events_total: 2,
  events_upcoming: 2,
};

function setupHandlers() {
  const capturedTaskQueries: URLSearchParams[] = [];

  server.use(
    http.get("*/api/v1/scheduler/planning-summary/", () =>
      HttpResponse.json(defaultSummary),
    ),
    http.get("*/api/v1/scheduler/tasks/", ({ request }) => {
      const url = new URL(request.url);
      capturedTaskQueries.push(url.searchParams);
      const status = url.searchParams.get("status");
      const offset = Number(url.searchParams.get("offset") ?? "0");

      if (status === "overdue") {
        return HttpResponse.json({ items: [mockTasksPage1[0]], count: 1 });
      }
      if (status === "completed") {
        return HttpResponse.json({ items: [mockTasksPage1[1]], count: 1 });
      }
      if (offset === 6) {
        return HttpResponse.json({ items: mockTasksPage2, count: 7 });
      }
      return HttpResponse.json({ items: mockTasksPage1, count: 7 });
    }),
    http.get("*/api/v1/scheduler/events/", () =>
      HttpResponse.json({ items: mockEvents, count: mockEvents.length }),
    ),
    http.get("*/api/v1/scheduler/timeline-compression/", () =>
      HttpResponse.json({
        is_timeline_compressed: false,
        compressed_timeline_message: null,
        days_until_wedding: 150,
      }),
    ),
  );

  return { capturedTaskQueries };
}

describe("WeddingPlanningTab (PlanningView)", () => {
  it("renders summary from backend, checklist and timeline together in one page", async () => {
    setupHandlers();
    render(<WeddingPlanningTab weddingUuid="w-1" />);

    await waitFor(() => {
      expect(screen.getByText("Confirmar local")).toBeInTheDocument();
      expect(screen.getByText("Reunião com Buffet")).toBeInTheDocument();
    });

    expect(screen.getByText("2/7")).toBeInTheDocument();
    expect(screen.getByText("Atrasada (5 dias)")).toBeInTheDocument();
    expect(screen.getByText("Reunião")).toBeInTheDocument();
    expect(screen.getByText("Pagamento")).toBeInTheDocument();
    expect(screen.getByText("Somente leitura")).toBeInTheDocument();
    expect(screen.getByText("Semanal")).toBeInTheDocument();
    expect(screen.getByText(/concluída em:/i)).toBeInTheDocument();
    expect(screen.getByText("1–6 de 7")).toBeInTheDocument();
  });

  it("paginates tasks server-side and sends status filters resetting offset", async () => {
    const { capturedTaskQueries } = setupHandlers();
    const user = userEvent.setup();
    render(<WeddingPlanningTab weddingUuid="w-1" />);

    await waitFor(() => {
      expect(screen.getByText("Confirmar local")).toBeInTheDocument();
    });

    expect(capturedTaskQueries[0].get("limit")).toBe("6");
    expect(capturedTaskQueries[0].get("offset")).toBe("0");

    await user.click(screen.getByRole("button", { name: "Próximo" }));
    await waitFor(() => {
      expect(screen.getByText("Tarefa da Página 2")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /atrasadas/i }));
    await waitFor(() => {
      expect(screen.getByText("Confirmar local")).toBeInTheDocument();
      expect(screen.queryByText("Tarefa da Página 2")).not.toBeInTheDocument();
    });

    const lastQuery = capturedTaskQueries[capturedTaskQueries.length - 1];
    expect(lastQuery.get("status")).toBe("overdue");
    expect(lastQuery.get("offset")).toBe("0");
  });

  it("fetches deep-linked task via GET /tasks/{uuid}/ when absent from page 1", async () => {
    setupHandlers();
    server.use(
      http.get("*/api/v1/scheduler/tasks/task-7/", () =>
        HttpResponse.json(mockTasksPage2[0]),
      ),
    );

    render(<WeddingPlanningTab weddingUuid="w-1" />, {
      initialEntries: ["/weddings/w-1?tab=planning&task_id=task-7"],
    });

    expect(
      await screen.findByRole("heading", { name: "Editar Item de Checklist" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Título")).toHaveValue("Tarefa da Página 2");
  });

  it("opens read-only details modal for payment events (BR-S01)", async () => {
    setupHandlers();
    const user = userEvent.setup();
    render(<WeddingPlanningTab weddingUuid="w-1" />);

    await waitFor(() => {
      expect(screen.getByText("Pagamento: Buffet - Parcela 1/3")).toBeInTheDocument();
    });

    await user.click(screen.getByText("Pagamento: Buffet - Parcela 1/3"));
    expect(await screen.findByText("Evento somente leitura")).toBeInTheDocument();
  });

  it("opens edit dialog for non-payment events and allows confirming delete", async () => {
    let deletedUuid: string | null = null;
    setupHandlers();
    server.use(
      http.delete("*/api/v1/scheduler/events/:uuid/", ({ params }) => {
        deletedUuid = String(params.uuid);
        return new HttpResponse(null, { status: 204 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingPlanningTab weddingUuid="w-1" />);

    await waitFor(() => {
      expect(screen.getByText("Reunião com Buffet")).toBeInTheDocument();
    });

    await user.click(screen.getByText("Reunião com Buffet"));
    expect(await screen.findByRole("heading", { name: "Editar Evento" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /excluir evento/i }));
    expect(await screen.findByRole("heading", { name: "Excluir Evento" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /deletar permanentemente/i }));
    await waitFor(() => {
      expect(deletedUuid).toBe("evt-1");
    });
  });

  it("keeps timeline visible when tasks API fails", async () => {
    server.use(
      http.get("*/api/v1/scheduler/planning-summary/", () =>
        HttpResponse.json(defaultSummary),
      ),
      http.get("*/api/v1/scheduler/tasks/", () =>
        HttpResponse.json({ detail: "Erro" }, { status: 500 }),
      ),
      http.get("*/api/v1/scheduler/events/", () =>
        HttpResponse.json({ items: mockEvents, count: mockEvents.length }),
      ),
      http.get("*/api/v1/scheduler/timeline-compression/", () =>
        HttpResponse.json({
          is_timeline_compressed: false,
          compressed_timeline_message: null,
          days_until_wedding: 150,
        }),
      ),
    );

    render(<WeddingPlanningTab weddingUuid="w-1" />);

    await waitFor(() => {
      expect(
        screen.getByText("Não foi possível carregar o checklist deste casamento."),
      ).toBeInTheDocument();
      expect(screen.getByText("Reunião com Buffet")).toBeInTheDocument();
    });
  });
});
