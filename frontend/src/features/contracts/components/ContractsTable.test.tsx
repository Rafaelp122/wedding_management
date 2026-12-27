import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent, within } from "@/test-utils";
import { ContractsTable } from "./ContractsTable";
import { createMockContract } from "@/test-data";

describe("ContractsTable", () => {
  it("exibe mensagem vazia quando não há contratos", () => {
    render(<ContractsTable contracts={[]} />);

    expect(
      screen.getByText("Nenhum contrato encontrado com os filtros aplicados."),
    ).toBeInTheDocument();
  });

  it("renderiza linhas da tabela com colunas corporativas e valores formatados", () => {
    const contract = createMockContract({
      uuid: "c-1",
      wedding: "wedding-uuid-1",
      wedding_name: "Lucas & Juliana",
      supplier_name: "Fornecedor Premier",
      supplier_phone: "(11) 99999-0000",
      supplier_email: "contato@premier.com",
      has_file: true,
      has_linked_expense: true,
      progress_percent: 40,
      name: "Serviço de Buffet",
      base_amount: "8000.00",
      total_amount: "8000.00",
      addendums_total: "1500.00",
      addendums_total_amount: "1500.00",
      effective_amount: "9500.00",
      total_amount_with_addendums: "9500.00",
      status: "SIGNED",
    });

    render(<ContractsTable contracts={[contract]} />);

    expect(screen.getAllByText("Lucas & Juliana").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Fornecedor Premier").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Serviço de Buffet").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("R$ 8.000,00")).toBeInTheDocument();
    expect(screen.getByText("+ R$ 1.500,00")).toBeInTheDocument();
    expect(screen.getAllByText("R$ 9.500,00").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Assinado").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("40% pago").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByLabelText("WhatsApp do fornecedor")).toBeInTheDocument();
    expect(screen.getByLabelText("E-mail do fornecedor")).toBeInTheDocument();
  });

  it("chama onViewDetails, onCancel e onDelete em desktop e mobile", async () => {
    const user = userEvent.setup();
    const onViewDetails = vi.fn();
    const onCancel = vi.fn();
    const onDelete = vi.fn();
    const contract = createMockContract({
      uuid: "c-2",
      name: "Fotografia",
      contract_type: "PLANNER",
      supplier: null,
      supplier_name: "",
      status: "PENDING",
    });

    render(
      <ContractsTable
        contracts={[contract]}
        showWeddingColumn={false}
        onViewDetails={onViewDetails}
        onCancel={onCancel}
        onDelete={onDelete}
      />,
    );

    // Ação no card mobile
    const detailsButtons = screen.getAllByRole("button", { name: /detalhes/i });
    await user.click(detailsButtons[0]);
    expect(onViewDetails).toHaveBeenCalledWith(contract);

    // Clique na linha da tabela desktop
    const table = within(screen.getByRole("table"));
    await user.click(table.getByText("Fotografia"));
    expect(onViewDetails).toHaveBeenCalledTimes(2);

    // Menu de ações (cancelar e excluir)
    const menus = screen.getAllByRole("button", { name: /ações do contrato/i });
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: /cancelar contrato/i }));
    expect(onCancel).toHaveBeenCalledWith(contract);

    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: /excluir/i }));
    expect(onDelete).toHaveBeenCalledWith(contract);
  });

  it("aciona ações desktop e link de contato com stopPropagation e data de assinatura", async () => {
    const user = userEvent.setup();
    const onViewDetails = vi.fn();
    const onCancel = vi.fn();
    const onDelete = vi.fn();
    const contract = createMockContract({
      uuid: "c-3",
      name: "Banda Ao Vivo",
      supplier_name: "Banda Top",
      supplier_phone: "(11) 98888-7777",
      supplier_email: "banda@top.com",
      signed_date: "2026-05-10",
      status: "PENDING",
      has_file: true,
    });

    render(
      <ContractsTable
        contracts={[contract]}
        onViewDetails={onViewDetails}
        onCancel={onCancel}
        onDelete={onDelete}
      />,
    );

    const table = within(screen.getByRole("table"));
    expect(table.getByText(/Assinado em/i)).toBeInTheDocument();

    // Links não propagam clique para a linha
    await user.click(table.getByLabelText("WhatsApp do fornecedor"));
    await user.click(table.getByLabelText("E-mail do fornecedor"));
    expect(onViewDetails).not.toHaveBeenCalled();

    // Botão Detalhes desktop
    await user.click(table.getByRole("button", { name: /detalhes/i }));
    expect(onViewDetails).toHaveBeenCalledTimes(1);

    // Menu mobile "Ver detalhes" e clique no card mobile
    const menus = screen.getAllByRole("button", { name: /ações do contrato/i });
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: /ver detalhes/i }));
    expect(onViewDetails).toHaveBeenCalledTimes(2);

    const mobileCardTitles = screen.getAllByText("Banda Ao Vivo");
    await user.click(mobileCardTitles[0]);
    expect(onViewDetails).toHaveBeenCalledTimes(3);

    // Menu desktop cancelar e excluir
    const desktopMenu = table.getByRole("button", { name: /ações do contrato/i });
    await user.click(desktopMenu);
    await user.click(await screen.findByRole("menuitem", { name: /cancelar contrato/i }));
    expect(onCancel).toHaveBeenCalledWith(contract);

    await user.click(desktopMenu);
    await user.click(await screen.findByRole("menuitem", { name: /excluir/i }));
    expect(onDelete).toHaveBeenCalledWith(contract);
  });
});
