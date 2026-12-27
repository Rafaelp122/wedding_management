import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent, within } from "@/test-utils";
import { createMockItem } from "@/test-data";
import { SupplyItemsTableView } from "./SupplyItemsTableView";

function buildCallbacks() {
  return {
    onEdit: vi.fn(),
    onDelete: vi.fn(),
    onDiscard: vi.fn(),
    onInclude: vi.fn(),
    onStart: vi.fn(),
    onComplete: vi.fn(),
    onReopen: vi.fn(),
    onRevertToPending: vi.fn(),
    onDeliver: vi.fn(),
    onReturn: vi.fn(),
    onTransitionProcurement: vi.fn(),
  };
}

describe("SupplyItemsTableView", () => {
  it("renderiza tabela desktop e cards mobile com fallbacks de campos opcionais", () => {
    const completeItem = createMockItem({
      uuid: "i-1",
      name: "Mesa Imperial",
      description: "Madeira maciça",
      contract_name: "Locação Premium",
      supplier_name: "Móveis SA",
      quantity: 12,
      scope_status: "INCLUDED",
      procurement_status: "A_COTAR",
      acquisition_status: "PENDING",
      delivery_status: "PENDING",
    });
    const minimalItem = createMockItem({
      uuid: "i-2",
      name: "Guardanapo Linho",
      description: "",
      contract_name: undefined,
      supplier_name: undefined,
      quantity: 100,
      scope_status: "DISCARDED",
      rejection_reason: "Custo elevado",
      procurement_status: "CONTRATADO",
      acquisition_status: "DONE",
      delivery_status: "DELIVERED",
    });

    render(
      <SupplyItemsTableView
        items={[completeItem, minimalItem]}
        {...buildCallbacks()}
      />,
    );

    const table = within(screen.getByRole("table"));
    expect(table.getByText("Mesa Imperial")).toBeInTheDocument();
    expect(table.getByText("Madeira maciça")).toBeInTheDocument();
    expect(table.getByText("Contrato: Locação Premium")).toBeInTheDocument();
    expect(table.getByText("Móveis SA")).toBeInTheDocument();
    expect(table.getByText("12")).toBeInTheDocument();
    expect(table.getByText("Guardanapo Linho")).toBeInTheDocument();
    expect(table.getByText("—")).toBeInTheDocument();
    expect(table.getByText("Motivo: Custo elevado")).toBeInTheDocument();

    // Card mobile também exibe motivo de descarte e contrato · fornecedor
    expect(
      screen.getAllByText("Contrato: Locação Premium · Móveis SA"),
    ).toHaveLength(1);
    expect(screen.getAllByText("Motivo: Custo elevado")).toHaveLength(2);
  });

  it("aciona menu de ações para item PENDING (iniciar, cotação, entregar, descartar, editar, excluir)", async () => {
    const user = userEvent.setup();
    const callbacks = buildCallbacks();
    const item = createMockItem({
      uuid: "i-pending",
      name: "Arranjo Central",
      scope_status: "INCLUDED",
      procurement_status: "A_COTAR",
      acquisition_status: "PENDING",
      delivery_status: "PENDING",
    });

    render(<SupplyItemsTableView items={[item]} {...callbacks} />);

    const openMenu = async () => {
      const triggers = screen.getAllByRole("button", { name: "Ações do item" });
      await user.click(triggers[0]);
    };

    await openMenu();
    await user.click(await screen.findByRole("menuitem", { name: "Iniciar Aquisição" }));
    expect(callbacks.onStart).toHaveBeenCalledWith(item);

    await openMenu();
    await user.click(await screen.findByRole("menuitem", { name: "Marcar como Entregue" }));
    expect(callbacks.onDeliver).toHaveBeenCalledWith(item);

    await openMenu();
    await user.click(await screen.findByRole("menuitem", { name: "Descartar do Escopo" }));
    expect(callbacks.onDiscard).toHaveBeenCalledWith(item);

    await openMenu();
    await user.click(await screen.findByRole("menuitem", { name: "Editar" }));
    expect(callbacks.onEdit).toHaveBeenCalledWith(item);

    await openMenu();
    await user.click(await screen.findByRole("menuitem", { name: "Excluir" }));
    expect(callbacks.onDelete).toHaveBeenCalledWith(item);

    await openMenu();
    await user.click(await screen.findByRole("menuitem", { name: "Em Negociação" }));
    expect(callbacks.onTransitionProcurement).toHaveBeenCalledWith(
      item,
      "EM_NEGOCIACAO",
    );
  });

  it("aciona ações de item IN_PROGRESS (concluir e voltar para pendente)", async () => {
    const user = userEvent.setup();
    const callbacks = buildCallbacks();
    const item = createMockItem({
      uuid: "i-progress",
      name: "Toalha Jacquard",
      scope_status: "DESIRED",
      procurement_status: "EM_NEGOCIACAO",
      acquisition_status: "IN_PROGRESS",
      delivery_status: "RETURNED",
    });

    render(<SupplyItemsTableView items={[item]} {...callbacks} />);

    const openDesktopMenu = async () => {
      const table = within(screen.getByRole("table"));
      await user.click(table.getByRole("button", { name: "Ações do item" }));
    };

    await openDesktopMenu();
    await user.click(
      await screen.findByRole("menuitem", { name: "Marcar como Concluído" }),
    );
    expect(callbacks.onComplete).toHaveBeenCalledWith(item);

    await openDesktopMenu();
    await user.click(
      await screen.findByRole("menuitem", { name: "Voltar para Pendente" }),
    );
    expect(callbacks.onRevertToPending).toHaveBeenCalledWith(item);
  });

  it("aciona ações de item DONE + DELIVERED (reabrir e registrar devolução)", async () => {
    const user = userEvent.setup();
    const callbacks = buildCallbacks();
    const item = createMockItem({
      uuid: "i-done",
      name: "Taça Cristal",
      scope_status: "INCLUDED",
      procurement_status: "CONTRATADO",
      acquisition_status: "DONE",
      delivery_status: "DELIVERED",
    });

    render(<SupplyItemsTableView items={[item]} {...callbacks} />);

    const triggers = screen.getAllByRole("button", { name: "Ações do item" });
    await user.click(triggers[0]);
    await user.click(
      await screen.findByRole("menuitem", { name: "Reabrir Aquisição" }),
    );
    expect(callbacks.onReopen).toHaveBeenCalledWith(item);

    await user.click(triggers[0]);
    await user.click(
      await screen.findByRole("menuitem", { name: "Registrar Devolução" }),
    );
    expect(callbacks.onReturn).toHaveBeenCalledWith(item);
  });

  it("oculta ações operacionais e exibe reintegração em item DISCARDED", async () => {
    const user = userEvent.setup();
    const callbacks = buildCallbacks();
    const item = createMockItem({
      uuid: "i-discarded",
      name: "Cortina LED",
      scope_status: "DISCARDED",
      rejection_reason: "Fora do tema",
      acquisition_status: "PENDING",
      delivery_status: "PENDING",
    });

    render(<SupplyItemsTableView items={[item]} {...callbacks} />);

    const triggers = screen.getAllByRole("button", { name: "Ações do item" });
    await user.click(triggers[0]);

    expect(
      screen.queryByRole("menuitem", { name: "Iniciar Aquisição" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: "Alterar Cotação" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: "Marcar como Entregue" }),
    ).not.toBeInTheDocument();

    await user.click(
      await screen.findByRole("menuitem", { name: "Reintegrar ao Escopo" }),
    );
    expect(callbacks.onInclude).toHaveBeenCalledWith(item);
  });

  it("exibe vínculo de despesa, estimativa e aciona onCreateExpense apenas para item livre", async () => {
    const user = userEvent.setup();
    const onCreateExpense = vi.fn();
    const freeItem = createMockItem({
      uuid: "i-free",
      name: "Velas LED",
      quantity: 10,
      supplier_name: "Loja Luz",
      estimated_unit_price: "12.50",
      estimated_total: "125.00",
      contract: null,
      expense: null,
      scope_status: "INCLUDED",
      acquisition_status: "PENDING",
      delivery_status: "PENDING",
    });
    const expenseItem = createMockItem({
      uuid: "i-exp",
      name: "Plaquinhas",
      contract: null,
      expense: "exp-1",
      expense_name: "Compra Shopee",
      scope_status: "INCLUDED",
      acquisition_status: "PENDING",
      delivery_status: "PENDING",
    });

    render(
      <SupplyItemsTableView
        items={[freeItem, expenseItem]}
        {...buildCallbacks()}
        onCreateExpense={onCreateExpense}
      />,
    );

    const table = within(screen.getByRole("table"));
    expect(table.getByText("Despesa: Compra Shopee")).toBeInTheDocument();
    expect(table.getByText("Loja Luz")).toBeInTheDocument();
    expect(table.getByText(/12,50\/un/)).toBeInTheDocument();
    expect(table.getByText(/125,00/)).toBeInTheDocument();

    const menus = table.getAllByRole("button", { name: "Ações do item" });
    await user.click(menus[0]);
    await user.click(
      await screen.findByRole("menuitem", { name: "Criar despesa deste item" }),
    );
    expect(onCreateExpense).toHaveBeenCalledWith(freeItem);

    await user.click(menus[1]);
    expect(
      screen.queryByRole("menuitem", { name: "Criar despesa deste item" }),
    ).not.toBeInTheDocument();
  });
});
