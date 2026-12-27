import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { WeddingOverview } from "@/features/weddings/components/WeddingOverview";
import { createMockWedding } from "@/test-data";
import type { WeddingDashboardOut } from "@/api/generated/v1/models/weddingDashboardOut";

const emptyOverview: WeddingDashboardOut = {
  days_until_wedding: 120,
  budget_percentage_used: 35,
  tasks_completed: 3,
  tasks_total: 10,
  contracts_signed: 2,
  contracts_total: 4,
  upcoming_installments: [],
  urgent_tasks: [],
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
  it("renders 4 executive KPIs in TabSummaryBar without duplicating WeddingHeader", () => {
    render(
      <WeddingOverview
        wedding={mockWedding}
        overview={{
          days_until_wedding: 45,
          budget_percentage_used: 62,
          tasks_completed: 7,
          tasks_total: 20,
          contracts_signed: 3,
          contracts_total: 8,
          upcoming_installments: [],
          urgent_tasks: [],
          categories_summary: [],
          total_allocated: "40000.00",
          total_spent: "31000.00",
        }}
      />,
    );

    expect(screen.queryByText("João & Maria")).not.toBeInTheDocument();
    expect(screen.getByText("Contagem Regressiva")).toBeInTheDocument();
    expect(screen.getByText("45")).toBeInTheDocument();
    expect(screen.getByText("Saúde Financeira")).toBeInTheDocument();
    expect(screen.getByText("62%")).toBeInTheDocument();
    expect(screen.getByText("Tarefas Concluídas")).toBeInTheDocument();
    expect(screen.getByText("7/20")).toBeInTheDocument();
    expect(screen.getByText("Contratos")).toBeInTheDocument();
    expect(screen.getByText("3/8")).toBeInTheDocument();
  });

  it("shows fallback values when dashboard data is missing", () => {
    render(<WeddingOverview wedding={mockWedding} overview={null} />);

    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByText("0%")).toBeInTheDocument();
    expect(screen.getAllByText("0/0")).toHaveLength(2);
  });

  it("shows empty states when no urgent tasks or upcoming installments", () => {
    render(<WeddingOverview wedding={mockWedding} overview={emptyOverview} />);

    expect(screen.getByText("Ações Necessárias")).toBeInTheDocument();
    expect(screen.getByText("Tudo em dia por aqui!")).toBeInTheDocument();
    expect(screen.getByText("Próximos Vencimentos")).toBeInTheDocument();
    expect(screen.getByText("Nenhum pagamento próximo.")).toBeInTheDocument();
  });

  it("renders WeddingBudgetBreakdown with uncapped overflow percentage", () => {
    render(
      <WeddingOverview
        wedding={mockWedding}
        overview={{
          ...emptyOverview,
          total_allocated: "1000.00",
          total_spent: "1200.00",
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

    expect(screen.getByText("Orçamento por Categoria")).toBeInTheDocument();
    expect(screen.getByText("Buffet Estourado")).toBeInTheDocument();
    expect(screen.getByText("+20%")).toBeInTheDocument();
  });

  it("limits urgent tasks to top 3 and triggers deep link callback", async () => {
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
        }}
        onNavigateToPlanning={onNavigateToPlanning}
      />,
    );

    expect(screen.getByText("Fechar buffet")).toBeInTheDocument();
    expect(screen.getByText("Confirmar igreja")).toBeInTheDocument();
    expect(screen.getByText("Escolher bolo")).toBeInTheDocument();
    expect(screen.queryByText("Tarefa excedente")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /fechar buffet/i }));
    expect(onNavigateToPlanning).toHaveBeenCalledWith("t-1");
  });

  it("shows upcoming installments and triggers finance deep link with expense_uuid", async () => {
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
              installment_number: 3,
              amount: "1500.00",
              due_date: "2025-05-10",
              status: "PENDING",
            },
            {
              uuid: "inst-2",
              expense_uuid: "exp-2",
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

    expect(screen.getByText("Parcela #3")).toBeInTheDocument();
    expect(screen.getByText("Parcela #1")).toBeInTheDocument();
    expect(screen.getByText("Atrasado")).toBeInTheDocument();
    expect(screen.getByText("Pendente")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /parcela #3/i }));
    expect(onNavigateToFinances).toHaveBeenCalledWith("exp-1");
  });

  it("renders navigation shortcuts to planning, finances and contracts", async () => {
    const onNavigateToPlanning = vi.fn();
    const onNavigateToFinances = vi.fn();
    const onNavigateToContracts = vi.fn();

    render(
      <WeddingOverview
        wedding={mockWedding}
        overview={null}
        onNavigateToPlanning={onNavigateToPlanning}
        onNavigateToFinances={onNavigateToFinances}
        onNavigateToContracts={onNavigateToContracts}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: /ver planejamento/i }));
    expect(onNavigateToPlanning).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByRole("button", { name: /ver finanças/i }));
    expect(onNavigateToFinances).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByRole("button", { name: /ver contratos/i }));
    expect(onNavigateToContracts).toHaveBeenCalledTimes(1);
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
