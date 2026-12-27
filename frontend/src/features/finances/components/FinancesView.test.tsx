import type { ComponentProps } from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
vi.unmock("@/features/finances/components/FinancesView");
import { render, screen, waitFor, server, userEvent } from "@/test-utils";
import { http, HttpResponse } from "msw";
import { WeddingFinancesView } from "@/features/finances/components/FinancesView";
import { createMockExpense } from "@/test-data";
import "@/features/finances/components/expenses/ExpenseDetailSheet";

vi.mock("@/features/finances/components/FinancesDistributionChart", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/features/finances/components/FinancesDistributionChart")>();
  return { ...mod, WeddingFinancesDistributionChart: () => <div data-testid="distribution-chart" /> };
});

vi.mock("@/features/finances/components/expenses/CreateExpenseDialog", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/features/finances/components/expenses/CreateExpenseDialog")>();
  return {
    ...mod,
    CreateExpenseDialog: ({
      open,
      onOpenChange,
      onSuccess,
    }: ComponentProps<typeof mod.CreateExpenseDialog>) =>
      open ? (
        <div data-testid="create-expense-dialog">
          Nova Despesa
          <button onClick={() => onOpenChange(false)}>Fechar criação</button>
          <button onClick={() => onSuccess()}>Concluir criação</button>
        </div>
      ) : null,
  };
});

vi.mock("@/features/finances/components/FinancesGroupsSummary", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/features/finances/components/FinancesGroupsSummary")>();
  return {
    ...mod,
    WeddingFinancesGroupsSummary: ({ onCategoryChanged }: { onCategoryChanged: () => void }) => (
      <div>
        <button data-testid="mock-category-change-btn" onClick={onCategoryChanged}>
          Change Category
        </button>
      </div>
    ),
  };
});

vi.mock("@/features/finances/components/expenses/ExpensesTable", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/features/finances/components/expenses/ExpensesTable")>();
  return {
    ...mod,
    WeddingExpensesTable: ({
      expenses,
      onEditExpense,
      onDeleteExpense,
      onDetailExpense,
    }: ComponentProps<typeof mod.WeddingExpensesTable>) => (
      <div>
        {expenses.map((e) => (
          <div key={e.uuid}>{e.name}</div>
        ))}
        {expenses[0] ? (
          <>
            <button onClick={() => onEditExpense(expenses[0])}>Editar mock</button>
            <button onClick={() => onDeleteExpense(expenses[0])}>Excluir mock</button>
            <button onClick={() => onDetailExpense(expenses[0])}>Detalhar mock</button>
          </>
        ) : null}
      </div>
    ),
  };
});

const mockExpense = createMockExpense({ uuid: "e-1", name: "Buffet Premium" });

describe("WeddingFinancesView", () => {
  beforeEach(() => {
    server.use(
      http.get("*/api/v1/finances/summary/", () =>
        HttpResponse.json({
          total_estimated: "50000.00",
          total_allocated: "30000.00",
          unallocated_budget: "20000.00",
          total_committed: "25000.00",
          total_paid: "15000.00",
          total_pending: "10000.00",
          total_overdue: "0.00",
          overdue_count: 0,
          upcoming_7d_count: 0,
          upcoming_7d_amount: "0.00",
          expenses_count: 1,
          categories_count: 1,
        }),
      ),
      http.get("*/api/v1/finances/budgets/for-wedding/:weddingUuid/", () =>
        HttpResponse.json({
          uuid: "b-1",
          wedding: "w-1",
          total_estimated: "50000.00",
          total_overall_spent: "15000.00",
          notes: "",
        }),
      ),
      http.get("*/api/v1/finances/categories/", () =>
        HttpResponse.json({
          items: [],
          count: 0,
        }),
      ),
      http.get("*/api/v1/finances/expenses/", () =>
        HttpResponse.json({
          items: [],
          count: 0,
        }),
      ),
    );
  });

  it("shows skeleton placeholders when summary/budget is loading", () => {
    server.use(
      http.get("*/api/v1/finances/summary/", () => new Promise(() => {})),
    );

    render(<WeddingFinancesView weddingUuid="w-1" />);

    expect(screen.queryByText("Orçado")).not.toBeInTheDocument();
    expect(screen.queryByTestId("distribution-chart")).not.toBeInTheDocument();
  });

  it("renders TabSummaryBar KPIs and budget cap edit dialog", async () => {
    let patchPayload: unknown;
    server.use(
      http.patch("*/api/v1/finances/budgets/:uuid/", async ({ request }) => {
        patchPayload = await request.json();
        return HttpResponse.json({
          uuid: "b-1",
          wedding: "w-1",
          total_estimated: "80000.00",
          total_overall_spent: "15000.00",
          notes: "",
        });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingFinancesView weddingUuid="w-1" />);

    await waitFor(() => {
      expect(screen.getByText("Orçado")).toBeInTheDocument();
      expect(screen.getByText("Comprometido")).toBeInTheDocument();
      expect(screen.getByText("Pago")).toBeInTheDocument();
      expect(screen.getByText("Saldo Disponível")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /editar teto/i }));
    const input = await screen.findByLabelText(/teto estimado/i);
    await user.clear(input);
    await user.type(input, "80000");
    await user.click(screen.getByRole("button", { name: /salvar teto/i }));

    await waitFor(() => {
      expect(patchPayload).toEqual({ total_estimated: "80000" });
    });
  });

  it("keeps distribution chart collapsed by default and toggles on click", async () => {
    const user = userEvent.setup();
    render(<WeddingFinancesView weddingUuid="w-1" />);

    expect(screen.queryByTestId("distribution-chart")).not.toBeInTheDocument();

    const toggleBtn = await screen.findByRole("button", {
      name: /análise visual: distribuição por categoria/i,
    });
    expect(toggleBtn).toHaveAttribute("aria-expanded", "false");

    await user.click(toggleBtn);
    expect(toggleBtn).toHaveAttribute("aria-expanded", "true");
    expect(await screen.findByTestId("distribution-chart")).toBeInTheDocument();
  });

  it("applies status FilterChips and search query to expenses endpoint", async () => {
    const seenUrls: string[] = [];
    server.use(
      http.get("*/api/v1/finances/expenses/", ({ request }) => {
        seenUrls.push(request.url);
        return HttpResponse.json({ items: [mockExpense], count: 1 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingFinancesView weddingUuid="w-1" />);

    await waitFor(() => expect(screen.getAllByText("Buffet Premium")).toHaveLength(1));

    await user.click(screen.getByRole("button", { name: "Atrasadas" }));
    await waitFor(() => {
      expect(seenUrls.some((url) => url.includes("status=OVERDUE"))).toBe(true);
    });

    await user.type(screen.getByLabelText("Buscar despesas"), "Buffet");
    await waitFor(() => {
      expect(seenUrls.some((url) => url.includes("search=Buffet"))).toBe(true);
    });
  });

  it("opens the create expense dialog lazily when Nova Despesa is clicked", async () => {
    const user = userEvent.setup();
    render(<WeddingFinancesView weddingUuid="w-1" />);

    expect(screen.queryByTestId("create-expense-dialog")).not.toBeInTheDocument();

    const addButton = await screen.findByRole("button", { name: /nova despesa/i });
    await user.click(addButton);

    expect(await screen.findByTestId("create-expense-dialog")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Concluir criação" }));
    expect(screen.queryByTestId("create-expense-dialog")).not.toBeInTheDocument();
  });

  it("refetches budget, categories and summary when a category changes", async () => {
    let budgetRequests = 0;
    let categoryRequests = 0;
    let summaryRequests = 0;
    server.use(
      http.get("*/api/v1/finances/budgets/for-wedding/:weddingUuid/", () => {
        budgetRequests += 1;
        return HttpResponse.json({
          uuid: "b-1",
          wedding: "w-1",
          total_estimated: "50000.00",
          total_overall_spent: "15000.00",
          notes: "",
        });
      }),
      http.get("*/api/v1/finances/categories/", () => {
        categoryRequests += 1;
        return HttpResponse.json({ items: [], count: 0 });
      }),
      http.get("*/api/v1/finances/summary/", () => {
        summaryRequests += 1;
        return HttpResponse.json({
          total_estimated: "50000.00",
          total_allocated: "30000.00",
          unallocated_budget: "20000.00",
          total_committed: "25000.00",
          total_paid: "15000.00",
          total_pending: "10000.00",
          total_overdue: "0.00",
          overdue_count: 0,
          upcoming_7d_count: 0,
          upcoming_7d_amount: "0.00",
          expenses_count: 1,
          categories_count: 1,
        });
      }),
    );

    render(<WeddingFinancesView weddingUuid="w-1" />);
    const user = userEvent.setup();
    const categoryBtn = await screen.findByTestId("mock-category-change-btn");
    await user.click(categoryBtn);

    await waitFor(() => {
      expect(budgetRequests).toBeGreaterThanOrEqual(2);
      expect(categoryRequests).toBeGreaterThanOrEqual(2);
      expect(summaryRequests).toBeGreaterThanOrEqual(2);
    });
  });

  it("opens, closes and updates an expense", async () => {
    let expenseRequests = 0;
    let updateRequests = 0;
    server.use(
      http.get("*/api/v1/finances/expenses/", () => {
        expenseRequests += 1;
        return HttpResponse.json({ items: [mockExpense], count: 1 });
      }),
      http.patch("*/api/v1/finances/expenses/:uuid/", () => {
        updateRequests += 1;
        return HttpResponse.json(mockExpense);
      }),
    );

    const user = userEvent.setup();
    render(<WeddingFinancesView weddingUuid="w-1" />);

    await waitFor(() => expect(expenseRequests).toBeGreaterThanOrEqual(1));
    const requestsBeforeActions = expenseRequests;

    await user.click(await screen.findByRole("button", { name: "Editar mock" }));
    expect(
      await screen.findByRole("heading", { name: "Editar Despesa" }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("heading", { name: "Editar Despesa" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Editar mock" }));
    await user.click(screen.getByRole("button", { name: "Salvar Alterações" }));
    await waitFor(() => {
      expect(updateRequests).toBeGreaterThanOrEqual(1);
      expect(
        screen.queryByRole("heading", { name: "Editar Despesa" }),
      ).not.toBeInTheDocument();
    });

    await waitFor(() =>
      expect(expenseRequests).toBeGreaterThan(requestsBeforeActions),
    );
  });

  it("opens, closes and deletes an expense", async () => {
    let expenseRequests = 0;
    let deleteRequests = 0;
    server.use(
      http.get("*/api/v1/finances/expenses/", () => {
        expenseRequests += 1;
        return HttpResponse.json({ items: [mockExpense], count: 1 });
      }),
      http.delete("*/api/v1/finances/expenses/:uuid/", () => {
        deleteRequests += 1;
        return new HttpResponse(null, { status: 204 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingFinancesView weddingUuid="w-1" />);

    await waitFor(() => expect(expenseRequests).toBeGreaterThanOrEqual(1));
    const requestsBeforeDelete = expenseRequests;

    await user.click(await screen.findByRole("button", { name: "Excluir mock" }));
    expect(
      await screen.findByRole("heading", { name: "Deletar Despesa" }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("heading", { name: "Deletar Despesa" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Excluir mock" }));
    await user.type(
      screen.getByPlaceholderText(/digite o nome aqui/i),
      "Buffet Premium",
    );
    await user.click(
      screen.getByRole("button", { name: "Deletar Permanentemente" }),
    );
    await waitFor(() => {
      expect(deleteRequests).toBe(1);
      expect(screen.queryByRole("heading", { name: "Deletar Despesa" })).not.toBeInTheDocument();
    });

    await waitFor(() =>
      expect(expenseRequests).toBeGreaterThan(requestsBeforeDelete),
    );
  });

  it("opens and closes the expense detail sheet", async () => {
    server.use(
      http.get("*/api/v1/finances/expenses/", () =>
        HttpResponse.json({ items: [mockExpense], count: 1 }),
      ),
      http.get("*/api/v1/finances/expenses/:uuid/", () =>
        HttpResponse.json(mockExpense),
      ),
      http.get("*/api/v1/finances/installments/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
    );

    const user = userEvent.setup();
    render(<WeddingFinancesView weddingUuid="w-1" />);

    await user.click(
      await screen.findByRole("button", { name: "Detalhar mock" }),
    );
    expect(
      await screen.findByRole("heading", { name: /Buffet Premium/i }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(
      screen.queryByRole("heading", { name: /Buffet Premium/i }),
    ).not.toBeInTheDocument();
  });

  it("auto opens expense detail sheet when expense_id URL parameter is present", async () => {
    server.use(
      http.get("*/api/v1/finances/expenses/", () =>
        HttpResponse.json({ items: [mockExpense], count: 1 }),
      ),
      http.get("*/api/v1/finances/expenses/:uuid/", () =>
        HttpResponse.json(mockExpense),
      ),
      http.get("*/api/v1/finances/installments/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
    );

    render(<WeddingFinancesView weddingUuid="w-1" />, {
      initialEntries: ["/weddings/w-1?tab=finances&expense_id=e-1"],
    });

    expect(
      await screen.findByRole("heading", { name: /Buffet Premium/i }),
    ).toBeInTheDocument();
  });
});
