import { beforeEach, describe, expect, it, vi } from "vitest";
import { http, HttpResponse } from "msw";
import { render, screen, userEvent, waitFor, within } from "@/test-utils";
import { server } from "@/mocks/server";
import { createMockContract } from "@/test-data";
import { WeddingContractsTab } from "./WeddingContractsTab";

vi.unmock("@/features/contracts/components/WeddingContractsTab");

const WEDDING_UUID = "w-1";

describe("WeddingContractsTab", () => {
  const supplierContract = createMockContract({
    uuid: "c-supplier",
    wedding: WEDDING_UUID,
    contract_type: "SUPPLIER",
    name: "Buffet Jardim",
    supplier_name: "Jardim Gourmet",
    status: "SIGNED",
    total_amount: "10000.00",
    effective_amount: "12000.00",
    addendums_total: "2000.00",
    addendums_count: 1,
    has_linked_expense: true,
    progress_percent: 50,
  });

  const plannerContract = createMockContract({
    uuid: "c-planner",
    wedding: WEDDING_UUID,
    contract_type: "PLANNER",
    supplier: null,
    supplier_name: "",
    name: "Assessoria Completa",
    status: "PENDING",
    total_amount: "6000.00",
    effective_amount: "6000.00",
  });

  beforeEach(() => {
    vi.clearAllMocks();
    server.use(
      http.get("*/api/v1/contracts/", ({ request }) => {
        const url = new URL(request.url);
        const type = url.searchParams.get("contract_type");
        const status = url.searchParams.get("status");
        const search = url.searchParams.get("search")?.toLowerCase() ?? "";
        let items = [supplierContract, plannerContract];
        if (type) items = items.filter((c) => c.contract_type === type);
        if (status) items = items.filter((c) => c.status === status);
        if (search) items = items.filter((c) => (c.name ?? "").toLowerCase().includes(search));
        return HttpResponse.json({ items, count: items.length });
      }),
      http.get("*/api/v1/contracts/summary/", () =>
        HttpResponse.json({
          total: 2,
          draft: 0,
          pending: 1,
          signed: 1,
          canceled: 0,
          supplier_count: 1,
          planner_count: 1,
          effective_total: "18000.00",
          pending_addendums_total: "500.00",
          expiring_soon: 0,
        }),
      ),
    );
  });

  it("renders summary bar, type/status filter chips, and both contract types", async () => {
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Buffet Jardim")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Assessoria Completa").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("R$ 18.000,00")).toBeInTheDocument();
    expect(screen.getByText("+ R$ 500,00 em adit. pend.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /fornecedores/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^assessoria/i })).toBeInTheDocument();
  });

  it("filters by contract type, status, and search server-side", async () => {
    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Buffet Jardim")).length).toBeGreaterThanOrEqual(1);
    await user.click(screen.getByRole("button", { name: /^assessoria/i }));

    await waitFor(() => {
      expect(screen.queryByText("Buffet Jardim")).not.toBeInTheDocument();
    });
    expect(screen.getAllByText("Assessoria Completa").length).toBeGreaterThanOrEqual(1);

    const typeGroup = within(
      screen.getByRole("group", { name: "Filtrar contratos por tipo" }),
    );
    await user.click(typeGroup.getByRole("button", { name: /^todos\b/i }));
    await user.click(screen.getByRole("button", { name: /^assinado\b/i }));
    await waitFor(() => {
      expect(screen.queryByText("Assessoria Completa")).not.toBeInTheDocument();
    });

    await user.type(screen.getByLabelText("Buscar contratos"), "Inexistente");
    expect(await screen.findByText("Nenhum contrato encontrado")).toBeInTheDocument();
  });

  it("renders empty unfiltered state and opens upload dialog", async () => {
    server.use(
      http.get("*/api/v1/contracts/", () => HttpResponse.json({ items: [], count: 0 })),
    );

    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect(await screen.findByText("Nenhum contrato cadastrado ainda")).toBeInTheDocument();
    const newButtons = screen.getAllByRole("button", { name: /novo contrato/i });
    await user.click(newButtons[0]);
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("renders error alert and retries on button click", async () => {
    let calls = 0;
    server.use(
      http.get("*/api/v1/contracts/", () => {
        calls += 1;
        if (calls === 1) {
          return HttpResponse.json({ detail: "Falha ao carregar" }, { status: 500 });
        }
        return HttpResponse.json({ items: [supplierContract], count: 1 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect(await screen.findByText("Falha ao carregar")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /tentar novamente/i }));
    expect((await screen.findAllByText("Buffet Jardim")).length).toBeGreaterThanOrEqual(1);
  });

  it("handles pagination when total exceeds page size", async () => {
    const requestedOffsets: string[] = [];
    server.use(
      http.get("*/api/v1/contracts/", ({ request }) => {
        const url = new URL(request.url);
        requestedOffsets.push(url.searchParams.get("offset") ?? "0");
        return HttpResponse.json({ items: [supplierContract], count: 15 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Buffet Jardim")).length).toBeGreaterThanOrEqual(1);
    const nextBtn = screen.getByRole("button", { name: /próximo/i });
    await user.click(nextBtn);
    await waitFor(() => {
      expect(requestedOffsets).toContain("10");
    });
  });

  it("opens detail, cancel and delete dialogs and deletes a non-signed contract", async () => {
    let deletedUuid = "";
    server.use(
      http.get("*/api/v1/contracts/:uuid/details/", () =>
        HttpResponse.json(plannerContract),
      ),
      http.get("*/api/v1/contracts/:uuid/addendums/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
      http.delete("*/api/v1/contracts/:uuid/", ({ params }) => {
        deletedUuid = String(params.uuid);
        return new HttpResponse(null, { status: 204 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Assessoria Completa")).length).toBeGreaterThanOrEqual(1);

    // Abrir detalhes
    const detailsButtons = screen.getAllByRole("button", { name: /detalhes/i });
    await user.click(detailsButtons[1]);
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    await user.keyboard("{Escape}");

    // Abrir cancelamento
    const actionMenus = screen.getAllByRole("button", { name: /ações do contrato/i });
    await user.click(actionMenus[1]);
    await user.click(await screen.findByRole("menuitem", { name: /cancelar contrato/i }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    await user.keyboard("{Escape}");

    // Abrir e confirmar exclusão
    await user.click(actionMenus[1]);
    await user.click(await screen.findByRole("menuitem", { name: /excluir/i }));
    expect(await screen.findByText("Excluir Contrato")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /deletar permanentemente/i }));
    await waitFor(() => {
      expect(deletedUuid).toBe("c-planner");
    });
  });

  it("renders empty state without filters and opens upload dialog", async () => {
    server.use(
      http.get("*/api/v1/contracts/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
    );

    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect(
      await screen.findByText("Nenhum contrato cadastrado ainda"),
    ).toBeInTheDocument();
    const buttons = screen.getAllByRole("button", { name: /novo contrato/i });
    await user.click(buttons[buttons.length - 1]);
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("handles canceling a contract via CancelContractDialog", async () => {
    let canceled = false;
    server.use(
      http.post("*/api/v1/contracts/:uuid/transition/", () => {
        canceled = true;
        return HttpResponse.json({ ...plannerContract, status: "CANCELED" });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Assessoria Completa")).length).toBeGreaterThanOrEqual(1);
    const actionMenus = screen.getAllByRole("button", { name: /ações do contrato/i });
    await user.click(actionMenus[1]);
    await user.click(await screen.findByRole("menuitem", { name: /cancelar contrato/i }));
    await user.click(await screen.findByRole("button", { name: /confirmar cancelamento/i }));
    await waitFor(() => {
      expect(canceled).toBe(true);
    });
  });

  it("navigates to finances tab with expense_uuid when clicking linked expense", async () => {
    const onNavigateToFinances = vi.fn();
    server.use(
      http.get("*/api/v1/contracts/:uuid/details/", () =>
        HttpResponse.json({
          contract: { ...supplierContract, expense_uuid: "exp-1" },
          items: [],
          addendums: [],
        }),
      ),
    );

    const user = userEvent.setup();
    render(
      <WeddingContractsTab
        weddingUuid={WEDDING_UUID}
        onNavigateToFinances={onNavigateToFinances}
      />,
    );

    expect((await screen.findAllByText("Buffet Jardim")).length).toBeGreaterThanOrEqual(1);
    const detailsButtons = screen.getAllByRole("button", { name: /detalhes/i });
    await user.click(detailsButtons[0]);

    await user.click(
      await screen.findByRole("button", { name: /ver detalhes da despesa/i }),
    );
    expect(onNavigateToFinances).toHaveBeenCalledWith("exp-1");
  });

  it("opens pre-filled CreateExpenseDialog when generating expense from contract", async () => {
    let submittedBody: unknown;
    server.use(
      http.get("*/api/v1/contracts/:uuid/details/", () =>
        HttpResponse.json({
          contract: { ...plannerContract, has_linked_expense: false },
          items: [],
          addendums: [],
        }),
      ),
      http.get("*/api/v1/finances/categories/", () =>
        HttpResponse.json({
          items: [{ uuid: "cat-1", name: "Assessoria" }],
          count: 1,
        }),
      ),
      http.get("*/api/v1/finances/expenses/contracts-lookup/", () =>
        HttpResponse.json({
          items: [{ uuid: "c-planner", name: "Assessoria Completa" }],
          count: 1,
        }),
      ),
      http.post("*/api/v1/finances/expenses/", async ({ request }) => {
        submittedBody = await request.json();
        return HttpResponse.json({ uuid: "exp-new" }, { status: 201 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Assessoria Completa")).length).toBeGreaterThanOrEqual(1);
    const detailsButtons = screen.getAllByRole("button", { name: /detalhes/i });
    await user.click(detailsButtons[1]);

    await user.click(
      await screen.findByRole("button", { name: /gerar despesa/i }),
    );

    expect(await screen.findByText("Nova Despesa")).toBeInTheDocument();
    expect(screen.getByLabelText("Nome da Despesa")).toHaveValue(
      "Assessoria Completa",
    );
    expect(screen.getByLabelText("Valor Estimado")).toHaveValue(6000);
    expect(screen.getByLabelText("Valor Real (Contratado)")).toHaveValue(6000);

    await user.click(screen.getByRole("combobox", { name: /categoria/i }));
    await user.click(await screen.findByRole("option", { name: "Assessoria" }));
    await user.click(screen.getByRole("button", { name: /criar despesa/i }));

    await waitFor(() => {
      expect(submittedBody).toMatchObject({
        category: "cat-1",
        contract: "c-planner",
        name: "Assessoria Completa",
        estimated_amount: 6000,
        actual_amount: 6000,
      });
    });
  });
});
