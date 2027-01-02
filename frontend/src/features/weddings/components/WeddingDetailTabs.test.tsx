import { describe, expect, it } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { WeddingDetailTabs } from "@/features/weddings/components/WeddingDetailTabs";
import { createMockWedding } from "@/test-data";

const mockWedding = createMockWedding({
  groom_name: "João",
  bride_name: "Maria",
});

const mockOverview = {
  days_until_wedding: 120,
  budget_percentage_used: 45,
  tasks_completed: 10,
  tasks_total: 20,
  contracts_signed: 4,
  contracts_total: 8,
  urgent_tasks: [
    {
      uuid: "task-1",
      title: "Confirmar buffet",
      due_date: "2027-01-10",
    },
  ],
  upcoming_installments: [
    {
      uuid: "inst-1",
      expense_uuid: "exp-1",
      expense_name: "Buffet Jardim",
      installment_number: 1,
      amount: "1500.00",
      due_date: "2027-01-15",
      status: "PENDING",
    },
  ],
  categories_summary: [],
};

describe("WeddingDetailTabs", () => {
  it("renders all 5 tab triggers including Contratos", () => {
    render(<WeddingDetailTabs wedding={mockWedding} />);

    expect(
      screen.getByRole("tab", { name: /visão geral/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("tab", { name: /planejamento/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /finanças/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /contratos/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /logística/i })).toBeInTheDocument();
  });

  it("selects general tab by default", () => {
    render(<WeddingDetailTabs wedding={mockWedding} />);

    const generalTab = screen.getByRole("tab", { name: /visão geral/i });
    expect(generalTab).toHaveAttribute("data-state", "active");
  });

  it("alternates tabs when clicked, updating searchParams", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />);
    const user = userEvent.setup();

    // Click "Finanças" tab trigger
    const financesTab = screen.getByRole("tab", { name: /finanças/i });
    await user.click(financesTab);

    // Verify it is active
    expect(financesTab).toHaveAttribute("data-state", "active");

    // Click "Logística" tab trigger
    const logisticsTab = screen.getByRole("tab", { name: /logística/i });
    await user.click(logisticsTab);
    expect(logisticsTab).toHaveAttribute("data-state", "active");
  });

  it("renders unified planning view without subtabs when clicking Planejamento", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />);
    const user = userEvent.setup();

    const planningTab = screen.getByRole("tab", { name: /planejamento/i });
    await user.click(planningTab);
    expect(planningTab).toHaveAttribute("data-state", "active");
    expect(await screen.findByTestId("mock-planning-tab")).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: /cronograma/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: /checklist/i })).not.toBeInTheDocument();
  });

  it("navigates to planning tab when clicking an urgent task in overview", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} overview={mockOverview} />);
    const user = userEvent.setup();

    const taskBtn = screen.getByRole("button", { name: /confirmar buffet/i });
    await user.click(taskBtn);

    const planningTab = screen.getByRole("tab", { name: /planejamento/i });
    expect(planningTab).toHaveAttribute("data-state", "active");
    expect(await screen.findByTestId("mock-planning-tab")).toBeInTheDocument();
  });

  it("navigates to finances tab when clicking an upcoming installment in overview", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} overview={mockOverview} />);
    const user = userEvent.setup();

    const instBtn = screen.getByRole("button", { name: /buffet jardim/i });
    await user.click(instBtn);

    // Verify "Finanças" tab trigger is now active
    const financesTab = screen.getByRole("tab", { name: /finanças/i });
    expect(financesTab).toHaveAttribute("data-state", "active");
  });

  it("restores the finances tab from the URL", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />, {
      initialEntries: ["/weddings/w-1?tab=finances"],
    });

    expect(screen.getByRole("tab", { name: /finanças/i })).toHaveAttribute(
      "data-state",
      "active",
    );
    expect(await screen.findByTestId("mock-finances-tab")).toBeInTheDocument();
  });

  it("restores the unified planning tab from legacy subtab URL", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />, {
      initialEntries: ["/weddings/w-1?tab=planning&subtab=checklist"],
    });

    expect(screen.getByRole("tab", { name: /planejamento/i })).toHaveAttribute(
      "data-state",
      "active",
    );
    expect(await screen.findByTestId("mock-planning-tab")).toBeInTheDocument();
  });

  it("activates finances tab dynamically when expense_id parameter is present in URL", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />, {
      initialEntries: ["/weddings/w-1?expense_id=exp-123"],
    });

    expect(screen.getByRole("tab", { name: /finanças/i })).toHaveAttribute(
      "data-state",
      "active",
    );
    expect(await screen.findByTestId("mock-finances-tab")).toBeInTheDocument();
  });

  it("activates contracts tab dynamically when contract_id parameter is present in URL", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />, {
      initialEntries: ["/weddings/w-1?contract_id=contract-123"],
    });

    expect(screen.getByRole("tab", { name: /contratos/i })).toHaveAttribute(
      "data-state",
      "active",
    );
    expect(await screen.findByTestId("mock-contracts-tab")).toBeInTheDocument();
  });

  it("redirects legacy ?tab=logistics&contract_id=... to contracts tab", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />, {
      initialEntries: ["/weddings/w-1?tab=logistics&contract_id=contract-123"],
    });

    expect(screen.getByRole("tab", { name: /contratos/i })).toHaveAttribute(
      "data-state",
      "active",
    );
    expect(await screen.findByTestId("mock-contracts-tab")).toBeInTheDocument();
  });

  it("activates planning tab when task_id parameter is present in URL", async () => {
    render(<WeddingDetailTabs wedding={mockWedding} />, {
      initialEntries: ["/weddings/w-1?task_id=task-123"],
    });

    expect(screen.getByRole("tab", { name: /planejamento/i })).toHaveAttribute(
      "data-state",
      "active",
    );
    expect(await screen.findByTestId("mock-planning-tab")).toBeInTheDocument();
  });
});
