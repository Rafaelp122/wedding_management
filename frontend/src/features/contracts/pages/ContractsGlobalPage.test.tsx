import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, userEvent, waitFor } from "@/test-utils";
import ContractsGlobalPage from "@/features/contracts/pages/ContractsGlobalPage";
import { createMockContract, createMockSupplier } from "@/test-data";
import { server } from "@/mocks/server";
import { http, HttpResponse } from "msw";

describe("ContractsGlobalPage", () => {
  const supplier1 = createMockSupplier({
    uuid: "s-1",
    name: "Buffet Imperial",
  });

  const contract1 = createMockContract({
    uuid: "c-1",
    wedding: "w-1",
    wedding_name: "Gabriel & Beatriz",
    contract_type: "SUPPLIER",
    supplier: "s-1",
    supplier_name: "Buffet Imperial",
    name: "Buffet Completo",
    base_amount: "10000.00",
    total_amount: "10000.00",
    addendums_count: 1,
    addendums_total: "2000.00",
    addendums_total_amount: "2000.00",
    effective_amount: "12000.00",
    total_amount_with_addendums: "12000.00",
    status: "SIGNED",
  });

  const contract2 = createMockContract({
    uuid: "c-2",
    wedding: "w-1",
    wedding_name: "Gabriel & Beatriz",
    contract_type: "PLANNER",
    supplier: null,
    supplier_name: "",
    name: "Assessoria Completa",
    base_amount: "5000.00",
    total_amount: "5000.00",
    addendums_count: 0,
    addendums_total: "0.00",
    effective_amount: "5000.00",
    status: "PENDING",
  });

  beforeEach(() => {
    vi.clearAllMocks();

    server.use(
      http.get("*/api/v1/contracts/", ({ request }) => {
        const url = new URL(request.url);
        const search = url.searchParams.get("search")?.toLowerCase() ?? "";
        const type = url.searchParams.get("contract_type");
        let items = [contract1, contract2];
        if (type) {
          items = items.filter((c) => c.contract_type === type);
        }
        if (search) {
          items = items.filter(
            (c) =>
              (c.name ?? "").toLowerCase().includes(search) ||
              (c.supplier_name ?? "").toLowerCase().includes(search) ||
              (c.wedding_name ?? "").toLowerCase().includes(search),
          );
        }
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
          effective_total: "17000.00",
          pending_addendums_total: "0.00",
          expiring_soon: 0,
        }),
      ),
      http.get("*/api/v1/suppliers/", () =>
        HttpResponse.json({ items: [supplier1], count: 1 }),
      ),
    );
  });

  it("renderiza o cabeçalho, métricas do summary e chips de tipo", async () => {
    render(<ContractsGlobalPage />);

    expect(
      await screen.findByRole("heading", { name: "Contratos" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Total de Contratos")).toBeInTheDocument();
    expect(screen.getByText("Formalizados / Assinados")).toBeInTheDocument();
    expect(screen.getByText("Pendentes de Assinatura")).toBeInTheDocument();
    expect(screen.getByText("Valor Efetivo Ativo")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /fornecedores/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /assessoria/i })).toBeInTheDocument();
  });

  it("renderiza wedding_name vindo da API e valores consolidados", async () => {
    render(<ContractsGlobalPage />);

    expect((await screen.findAllByText("Gabriel & Beatriz")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Buffet Completo").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Assessoria Completa").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("R$ 10.000,00")).toBeInTheDocument();
    expect(screen.getByText("+ R$ 2.000,00")).toBeInTheDocument();
    expect(screen.getAllByText("R$ 12.000,00").length).toBeGreaterThanOrEqual(1);
  });

  it("filtra contratos via busca textual server-side", async () => {
    const user = userEvent.setup();
    render(<ContractsGlobalPage />);

    expect((await screen.findAllByText("Buffet Completo")).length).toBeGreaterThanOrEqual(1);

    const searchInput = screen.getByPlaceholderText(/buscar por contrato/i);
    await user.type(searchInput, "Assessoria");

    await waitFor(() => {
      expect(screen.queryByText("Buffet Completo")).not.toBeInTheDocument();
    });
    expect(screen.getAllByText("Assessoria Completa").length).toBeGreaterThanOrEqual(1);
  });

  it("exibe estado vazio quando nenhum contrato coincide com a busca", async () => {
    const user = userEvent.setup();
    render(<ContractsGlobalPage />);

    expect((await screen.findAllByText("Buffet Completo")).length).toBeGreaterThanOrEqual(1);

    const searchInput = screen.getByPlaceholderText(/buscar por contrato/i);
    await user.type(searchInput, "Inexistente");

    expect(
      await screen.findByText("Nenhum contrato encontrado"),
    ).toBeInTheDocument();
  });

  it("abre o diálogo de detalhes ao clicar no botão Detalhes", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("*/api/v1/contracts/:uuid/details/", () =>
        HttpResponse.json({ contract: contract1, items: [], addendums: [] }),
      ),
    );

    render(<ContractsGlobalPage />);

    const detailButtons = await screen.findAllByRole("button", {
      name: /detalhes/i,
    });
    await user.click(detailButtons[0]);

    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("exibe mensagem de erro quando o carregamento de contratos falha", async () => {
    server.use(
      http.get("*/api/v1/contracts/", () =>
        HttpResponse.json(
          { detail: "Falha de conexão com o banco de dados." },
          { status: 500 },
        ),
      ),
    );

    render(<ContractsGlobalPage />);

    expect(
      await screen.findByText("Falha de conexão com o banco de dados."),
    ).toBeInTheDocument();
  });
});
