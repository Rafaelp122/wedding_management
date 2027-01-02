import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { WeddingOverview } from "@/features/weddings/components/WeddingOverview";
import { createMockWedding } from "@/test-data";
import type { WeddingDashboardOut } from "@/api/generated/v1/models/weddingDashboardOut";

const emptyOverview: WeddingDashboardOut = {
  days_until_wedding: 120,
  budget_percentage_used: 35,
  overdue_installments_count: 0,
  tasks_completed: 3,
  tasks_total: 10,
  contracts_signed: 2,
  contracts_total: 4,
  logistics_summary: {
    total: 0,
    included: 0,
    delivered: 0,
    to_quote: 0,
  },
  upcoming_installments: [],
  urgent_tasks: [],
  upcoming_events: [],
  categories_summary: [],
};

const mockWedding = createMockWedding({
  groom_name: "João",
  bride_name: "Maria",
  date: "2025-06-15",
  location: "São Paulo",
  total_budget: "50000.00",
});

describe("WeddingOverview", () => {
  it("renders 4 executive KPIs without duplicating WeddingHeader or budget breakdown", () => {
    render(
      <WeddingOverview
        wedding={mockWedding}
        overview={{
          ...emptyOverview,
          days_until_wedding: 45,
          budget_percentage_used: 62,
          overdue_installments_count: 2,
          contracts_signed: 3,
          contracts_total: 8,
          logistics_summary: {
            total: 12,
            included: 8,
            delivered: 5,
            to_quote: 3,
          },
          total_allocated: "40000.00",
          total_spent: "31000.00",
          categories_summary: [
            {
              uuid: "cat-1",
              name: "Buffet Estourado",
              allocated: "1000.00",
              spent: "1200.00",
              percentage: 120,
            },
          ],
        }}
      />,
    );

    expect(screen.queryByText("João & Maria")).not.toBeInTheDocument();
    expect(screen.queryByText("Orçamento por Categoria")).not.toBeInTheDocument();
    expect(screen.getByText("Contagem Regressiva")).toBeInTheDocument();
    expect(screen.getByText("45")).toBeInTheDocument();
    expect(screen.getByText("Finanças")).toBeInTheDocument();
    expect(screen.getByText("62%")).toBeInTheDocument();
    expect(screen.getByText("2 parcelas vencidas")).toBeInTheDocument();
    expect(screen.getByText("Contratos")).toBeInTheDocument();
    expect(screen.getByText("3/8")).toBeInTheDocument();
    expect(screen.getByText("Logística")).toBeInTheDocument();
    expect(screen.getByText("5/8")).toBeInTheDocument();
    expect(screen.getByText("3 a cotar")).toBeInTheDocument();
  });

  it("shows fallback values when dashboard data is missing", () => {
    render(<WeddingOverview wedding={mockWedding} overview={null} />);

    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByText("0%")).toBeInTheDocument();
    expect(screen.getAllByText("0/0")).toHaveLength(2);
  });

  it("shows empty states when no urgent tasks, upcoming events or installments", () => {
    render(<WeddingOverview wedding={mockWedding} overview={emptyOverview} />);

    expect(screen.getByText("Atenção no Planejamento")).toBeInTheDocument();
    expect(screen.getByText("Tudo em dia por aqui!")).toBeInTheDocument();
    expect(screen.getByText("Próximos Vencimentos")).toBeInTheDocument();
    expect(screen.getByText("Nenhum pagamento próximo.")).toBeInTheDocument();
  });

  it("limits urgent tasks and upcoming events to top 3 and triggers navigation callbacks", async () => {
    const onNavigateToPlanning = vi.fn();
    render(
      <WeddingOverview
        wedding={mockWedding}
        overview={{
          ...emptyOverview,
          urgent_tasks: [
            { uuid: "t-1", title: "Fechar buffet", due_date: "2025-04-01" },
            { uuid: "t-2", title: "Confirmar igreja", due_date: "2025-04-15" },
            { uuid: "t-3", title: "Escolher bolo", due_date: "2025-04-20" },
            { uuid: "t-4", title: "Tarefa excedente", due_date: "2025-04-25" },
          ],
          upcoming_events: [
            {
              uuid: "e-1",
              title: "Degustação do Menu",
              start_time: "2027-02-10T15:00:00Z",
              event_type: "degustacao",
              location: "Buffet Jardim",
            },
            {
              uuid: "e-2",
              title: "Visita ao Espaço",
              start_time: "2027-02-12T15:00:00Z",
              event_type: "visita",
              location: "",
            },
            {
              uuid: "e-3",
              title: "Reunião Final",
              start_time: "2027-02-14T15:00:00Z",
              event_type: "reuniao",
              location: "",
            },
            {
              uuid: "e-4",
              title: "Evento excedente",
              start_time: "2027-02-16T15:00:00Z",
              event_type: "outro",
              location: "",
            },
          ],
        }}
        onNavigateToPlanning={onNavigateToPlanning}
      />,
    );

    expect(screen.getByText("Fechar buffet")).toBeInTheDocument();
    expect(screen.queryByText("Tarefa excedente")).not.toBeInTheDocument();
    expect(screen.getByText("Degustação do Menu")).toBeInTheDocument();
    expect(screen.queryByText("Evento excedente")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /fechar buffet/i }));
    expect(onNavigateToPlanning).toHaveBeenCalledWith("t-1");

    await userEvent.click(screen.getByRole("button", { name: /degustação do menu/i }));
    expect(onNavigateToPlanning).toHaveBeenCalledWith();
  });

  it("shows expense name on upcoming installments and triggers finance deep link", async () => {
    const onNavigateToFinances = vi.fn();
    render(
      <WeddingOverview
        wedding={mockWedding}
        overview={{
          ...emptyOverview,
          upcoming_installments: [
            {
              uuid: "inst-1",
              expense_uuid: "exp-1",
              expense_name: "Buffet Jardim",
              installment_number: 3,
              amount: "1500.00",
              due_date: "2025-05-10",
              status: "PENDING",
            },
            {
              uuid: "inst-2",
              expense_uuid: "exp-2",
              expense_name: "",
              installment_number: 1,
              amount: "2000.00",
              due_date: "2025-04-20",
              status: "OVERDUE",
            },
          ],
        }}
        onNavigateToFinances={onNavigateToFinances}
      />,
    );

    expect(screen.getByText("Buffet Jardim")).toBeInTheDocument();
    expect(screen.getByText(/Parcela #3/)).toBeInTheDocument();
    expect(screen.getByText("Despesa")).toBeInTheDocument();
    expect(screen.getByText(/Parcela #1/)).toBeInTheDocument();
    expect(screen.getByText("Atrasado")).toBeInTheDocument();
    expect(screen.getByText("Pendente")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /buffet jardim/i }));
    expect(onNavigateToFinances).toHaveBeenCalledWith("exp-1");
  });

  it("renders navigation shortcuts to planning, finances, contracts and logistics", async () => {
    const onNavigateToPlanning = vi.fn();
    const onNavigateToFinances = vi.fn();
    const onNavigateToContracts = vi.fn();
    const onNavigateToLogistics = vi.fn();

    render(
      <WeddingOverview
        wedding={mockWedding}
        overview={null}
        onNavigateToPlanning={onNavigateToPlanning}
        onNavigateToFinances={onNavigateToFinances}
        onNavigateToContracts={onNavigateToContracts}
        onNavigateToLogistics={onNavigateToLogistics}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: /ver planejamento/i }));
    expect(onNavigateToPlanning).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByRole("button", { name: /ver finanças/i }));
    expect(onNavigateToFinances).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByRole("button", { name: /ver logística/i }));
    expect(onNavigateToLogistics).toHaveBeenCalledTimes(1);

    expect(onNavigateToContracts).not.toHaveBeenCalled();
  });

  it("renders PlannerContractSection with contract data and responds to edit and view contracts clicks", async () => {
    const onEditContract = vi.fn();
    const onNavigateToContracts = vi.fn();
    const weddingWithContract = createMockWedding({
      ...mockWedding,
      planner_contract: {
        uuid: "pc-1",
        service_tier: "COMPLETA",
        effective_amount: "9000.00",
        installments_count: 3,
        signed_date: "2025-01-10",
        status: "SIGNED",
        created_at: "2025-01-01T00:00:00Z",
        updated_at: "2025-01-01T00:00:00Z",
      },
    });

    const { container } = render(
      <WeddingOverview
        wedding={weddingWithContract}
        overview={null}
        onEditContract={onEditContract}
        onNavigateToContracts={onNavigateToContracts}
      />,
    );

    expect(screen.getByText("Contrato de Assessoria")).toBeInTheDocument();
    expect(screen.getByText("Assessoria Completa")).toBeInTheDocument();
    expect(container.textContent).toContain("9.000");

    await userEvent.click(screen.getByTitle("Editar contrato de assessoria"));
    expect(onEditContract).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByRole("button", { name: /ver contratos/i }));
    expect(onNavigateToContracts).toHaveBeenCalledTimes(1);
  });

  it("opens internal PlannerContractDialog when onEditContract is not provided", async () => {
    const weddingWithContract = createMockWedding({
      ...mockWedding,
      planner_contract: {
        uuid: "pc-2",
        service_tier: "COMPLETA",
        effective_amount: "9000.00",
        installments_count: 3,
        signed_date: "2025-01-10",
        status: "SIGNED",
        created_at: "2025-01-01T00:00:00Z",
        updated_at: "2025-01-01T00:00:00Z",
      },
    });

    render(<WeddingOverview wedding={weddingWithContract} overview={null} />);
    await userEvent.click(screen.getByTitle("Editar contrato de assessoria"));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });
});
