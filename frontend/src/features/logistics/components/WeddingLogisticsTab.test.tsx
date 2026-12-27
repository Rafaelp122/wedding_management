import { beforeEach, describe, expect, it, vi } from "vitest";
import { http, HttpResponse } from "msw";
import { render, screen, userEvent, waitFor } from "@/test-utils";
import { server } from "@/mocks/server";
import { createMockItem } from "@/test-data";
import { WeddingLogisticsTab } from "./WeddingLogisticsTab";

vi.unmock("@/features/logistics/components/WeddingLogisticsTab");

const WEDDING_UUID = "w-1";

describe("WeddingLogisticsTab", () => {
  const activeItem = createMockItem({
    uuid: "i-1",
    wedding: WEDDING_UUID,
    name: "Mesa Imperial",
    description: "Madeira maciça",
    contract_name: "Locação Premium",
    supplier_name: "Móveis SA",
    scope_status: "INCLUDED",
    procurement_status: "A_COTAR",
    acquisition_status: "PENDING",
    delivery_status: "PENDING",
  });

  const discardedItem = createMockItem({
    uuid: "i-2",
    wedding: WEDDING_UUID,
    name: "Cortina LED",
    scope_status: "DISCARDED",
    rejection_reason: "Fora do orçamento",
    procurement_status: "A_COTAR",
    acquisition_status: "PENDING",
    delivery_status: "PENDING",
  });

  beforeEach(() => {
    vi.clearAllMocks();
    server.use(
      http.get("*/api/v1/logistics/items/", ({ request }) => {
        const url = new URL(request.url);
        const scope = url.searchParams.get("scope_status");
        const search = url.searchParams.get("search")?.toLowerCase() ?? "";
        let items = [activeItem, discardedItem];
        if (scope) items = items.filter((i) => i.scope_status === scope);
        if (search) items = items.filter((i) => i.name.toLowerCase().includes(search));
        return HttpResponse.json({ items, count: items.length });
      }),
      http.get("*/api/v1/logistics/items/summary/", () =>
        HttpResponse.json({
          total: 2,
          scope_included: 1,
          scope_desired: 0,
          scope_discarded: 1,
          acquisition_pending: 2,
          acquisition_in_progress: 0,
          acquisition_done: 0,
          delivery_pending: 2,
          delivery_delivered: 0,
          delivery_returned: 0,
          procurement_a_cotar: 2,
          procurement_em_negociacao: 0,
          procurement_contratado: 0,
        }),
      ),
    );
  });

  it("renders SupplyItem summary, linked contract/supplier names, and hides operational actions for discarded items", async () => {
    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Mesa Imperial")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Locação Premium/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Cortina LED").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Fora do orçamento/).length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByRole("button", { name: /descartados/i }));
    await waitFor(() => {
      expect(screen.queryByText("Mesa Imperial")).not.toBeInTheDocument();
    });

    const menus = screen.getAllByRole("button", { name: /ações do item/i });
    await user.click(menus[0]);

    expect(
      await screen.findByRole("menuitem", { name: /reintegrar ao escopo/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /marcar como entregue/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /iniciar aquisição/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /alterar cotação/i }),
    ).not.toBeInTheDocument();
  });

  it("searches items and displays empty filtered state", async () => {
    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Mesa Imperial")).length).toBeGreaterThanOrEqual(1);
    await user.type(screen.getByLabelText("Buscar itens logísticos"), "Inexistente");
    expect(await screen.findByText("Nenhum item encontrado")).toBeInTheDocument();
  });

  it("renders error alert and retries on button click", async () => {
    let calls = 0;
    server.use(
      http.get("*/api/v1/logistics/items/", () => {
        calls += 1;
        if (calls === 1) {
          return HttpResponse.json({ detail: "Erro logístico" }, { status: 500 });
        }
        return HttpResponse.json({ items: [activeItem], count: 1 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect(await screen.findByText("Erro logístico")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /tentar novamente/i }));
    expect((await screen.findAllByText("Mesa Imperial")).length).toBeGreaterThanOrEqual(1);
  });

  it("renders empty unfiltered state and opens create dialog", async () => {
    server.use(
      http.get("*/api/v1/logistics/items/", () => HttpResponse.json({ items: [], count: 0 })),
    );

    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect(await screen.findByText("Nenhum item logístico planejado")).toBeInTheDocument();
    const newButtons = screen.getAllByRole("button", { name: /novo item/i });
    await user.click(newButtons[newButtons.length - 1]);
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("filtra itens por cotação, aquisição e entrega", async () => {
    const queries: string[] = [];
    server.use(
      http.get("*/api/v1/logistics/items/", ({ request }) => {
        queries.push(new URL(request.url).search);
        return HttpResponse.json({ items: [activeItem], count: 1 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Mesa Imperial")).length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByRole("combobox", { name: "Filtrar por cotação" }));
    await user.click(await screen.findByRole("option", { name: "A Cotar" }));

    await user.click(screen.getByRole("combobox", { name: "Filtrar por aquisição" }));
    await user.click(await screen.findByRole("option", { name: "Em Andamento" }));

    await user.click(screen.getByRole("combobox", { name: "Filtrar por entrega" }));
    await user.click(await screen.findByRole("option", { name: "Entregue" }));

    await waitFor(() => {
      expect(queries.some((q) => q.includes("procurement_status=A_COTAR"))).toBe(true);
      expect(queries.some((q) => q.includes("status=IN_PROGRESS"))).toBe(true);
      expect(queries.some((q) => q.includes("delivery_status=DELIVERED"))).toBe(true);
    });
  });

  it("handles pagination when item count exceeds page size", async () => {
    const offsets: string[] = [];
    server.use(
      http.get("*/api/v1/logistics/items/", ({ request }) => {
        const url = new URL(request.url);
        offsets.push(url.searchParams.get("offset") ?? "0");
        return HttpResponse.json({ items: [activeItem], count: 15 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Mesa Imperial")).length).toBeGreaterThanOrEqual(1);
    await user.click(screen.getByRole("button", { name: /próximo/i }));
    await waitFor(() => {
      expect(offsets).toContain("10");
    });
  });

  it("triggers start, discard dialog and delete confirmation on active item", async () => {
    let started = false;
    let discardedReason = "";
    let deleted = false;
    server.use(
      http.post("*/api/v1/logistics/items/:uuid/start/", () => {
        started = true;
        return HttpResponse.json({ ...activeItem, acquisition_status: "IN_PROGRESS" });
      }),
      http.post("*/api/v1/logistics/items/:uuid/discard/", async ({ request }) => {
        const body = (await request.json()) as { rejection_reason: string };
        discardedReason = body.rejection_reason;
        return HttpResponse.json({
          ...activeItem,
          scope_status: "DISCARDED",
          rejection_reason: body.rejection_reason,
        });
      }),
      http.delete("*/api/v1/logistics/items/:uuid/", () => {
        deleted = true;
        return new HttpResponse(null, { status: 204 });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Mesa Imperial")).length).toBeGreaterThanOrEqual(1);

    // Iniciar aquisição
    const menus = screen.getAllByRole("button", { name: /ações do item/i });
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: /iniciar aquisição/i }));
    await waitFor(() => {
      expect(started).toBe(true);
    });

    // Abrir e confirmar descarte com justificativa obrigatória
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: /descartar/i }));
    const confirmDiscard = await screen.findByRole("button", { name: /confirmar descarte/i });
    expect(confirmDiscard).toBeDisabled();
    await user.type(screen.getByLabelText(/motivo do descarte/i), "Troca de fornecedor");
    expect(confirmDiscard).not.toBeDisabled();
    await user.click(confirmDiscard);
    await waitFor(() => {
      expect(discardedReason).toBe("Troca de fornecedor");
    });

    // Abrir e confirmar exclusão
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: /excluir/i }));
    expect(await screen.findByText("Excluir Item")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /deletar permanentemente/i }));
    await waitFor(() => {
      expect(deleted).toBe(true);
    });
  });

  it("opens edit dialog from active item menu", async () => {
    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Mesa Imperial")).length).toBeGreaterThanOrEqual(1);
    const menus = screen.getAllByRole("button", { name: /ações do item/i });
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: /editar/i }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("cancela descarte e executa transições completas de ciclo de vida", async () => {
    const called: string[] = [];
    const inProgressItem = createMockItem({
      uuid: "i-prog",
      wedding: WEDDING_UUID,
      name: "Toalha Azul",
      scope_status: "INCLUDED",
      procurement_status: "A_COTAR",
      acquisition_status: "IN_PROGRESS",
      delivery_status: "PENDING",
    });
    const doneDeliveredItem = createMockItem({
      uuid: "i-done",
      wedding: WEDDING_UUID,
      name: "Taça Ouro",
      scope_status: "INCLUDED",
      procurement_status: "CONTRATADO",
      acquisition_status: "DONE",
      delivery_status: "DELIVERED",
    });

    server.use(
      http.get("*/api/v1/logistics/items/", () =>
        HttpResponse.json({
          items: [inProgressItem, doneDeliveredItem, discardedItem],
          count: 3,
        }),
      ),
      http.post("*/api/v1/logistics/items/:uuid/complete/", () => {
        called.push("complete");
        return HttpResponse.json(inProgressItem);
      }),
      http.post("*/api/v1/logistics/items/:uuid/revert-to-pending/", () => {
        called.push("revert");
        return HttpResponse.json(inProgressItem);
      }),
      http.post("*/api/v1/logistics/items/:uuid/deliver/", () => {
        called.push("deliver");
        return HttpResponse.json(inProgressItem);
      }),
      http.post("*/api/v1/logistics/items/:uuid/transition-procurement/", () => {
        called.push("procurement");
        return HttpResponse.json(inProgressItem);
      }),
      http.post("*/api/v1/logistics/items/:uuid/reopen/", () => {
        called.push("reopen");
        return HttpResponse.json(doneDeliveredItem);
      }),
      http.post("*/api/v1/logistics/items/:uuid/return/", () => {
        called.push("return");
        return HttpResponse.json(doneDeliveredItem);
      }),
      http.post("*/api/v1/logistics/items/:uuid/include/", () => {
        called.push("include");
        return HttpResponse.json(discardedItem);
      }),
    );

    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Toalha Azul")).length).toBeGreaterThanOrEqual(1);
    const menus = screen.getAllByRole("button", { name: /ações do item/i });

    // Item 0 (inProgressItem): concluir, voltar, entregar, cotação, cancelar descarte
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: "Marcar como Concluído" }));
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: "Voltar para Pendente" }));
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: "Marcar como Entregue" }));
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: "Em Negociação" }));
    await user.click(menus[0]);
    await user.click(await screen.findByRole("menuitem", { name: "Descartar do Escopo" }));
    await user.click(await screen.findByRole("button", { name: "Cancelar" }));

    // Item 1 (doneDeliveredItem): reabrir, devolver
    await user.click(menus[1]);
    await user.click(await screen.findByRole("menuitem", { name: "Reabrir Aquisição" }));
    await user.click(menus[1]);
    await user.click(await screen.findByRole("menuitem", { name: "Registrar Devolução" }));

    // Item 2 (discardedItem): reintegrar
    await user.click(menus[2]);
    await user.click(await screen.findByRole("menuitem", { name: "Reintegrar ao Escopo" }));

    await waitFor(() => {
      expect(called).toEqual(
        expect.arrayContaining([
          "complete",
          "revert",
          "deliver",
          "procurement",
          "reopen",
          "return",
          "include",
        ]),
      );
    });
  });

  it("cria despesa a partir de item livre e vincula via PATCH", async () => {
    let createdExpensePayload: unknown;
    let patchedItemPayload: unknown;
    const freeItem = createMockItem({
      uuid: "i-free",
      wedding: WEDDING_UUID,
      name: "Velas LED",
      description: "Kit com pilhas",
      quantity: 10,
      supplier: "sup-1",
      supplier_name: "Loja Luz",
      estimated_unit_price: "12.50",
      estimated_total: "125.00",
      contract: null,
      expense: null,
      scope_status: "INCLUDED",
      procurement_status: "A_COTAR",
      acquisition_status: "PENDING",
      delivery_status: "PENDING",
    });

    server.use(
      http.get("*/api/v1/logistics/items/", () =>
        HttpResponse.json({ items: [freeItem], count: 1 }),
      ),
      http.get("*/api/v1/finances/categories/", () =>
        HttpResponse.json({
          items: [{ uuid: "cat-1", name: "Decoração" }],
          count: 1,
        }),
      ),
      http.get("*/api/v1/finances/expenses/contracts-lookup/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
      http.get("*/api/v1/suppliers/", () =>
        HttpResponse.json({
          items: [{ uuid: "sup-1", name: "Loja Luz" }],
          count: 1,
        }),
      ),
      http.post("*/api/v1/finances/expenses/", async ({ request }) => {
        createdExpensePayload = await request.json();
        return HttpResponse.json({ uuid: "exp-new" }, { status: 201 });
      }),
      http.patch("*/api/v1/logistics/items/:uuid/", async ({ request }) => {
        patchedItemPayload = await request.json();
        return HttpResponse.json({ ...freeItem, expense: "exp-new" });
      }),
    );

    const user = userEvent.setup();
    render(<WeddingLogisticsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Velas LED")).length).toBeGreaterThanOrEqual(1);
    const menus = screen.getAllByRole("button", { name: /ações do item/i });
    await user.click(menus[0]);
    await user.click(
      await screen.findByRole("menuitem", { name: /criar despesa deste item/i }),
    );

    expect(await screen.findByText("Nova Despesa")).toBeInTheDocument();
    expect(screen.getByLabelText("Nome da Despesa")).toHaveValue("Velas LED");
    expect(screen.getByLabelText("Valor Estimado")).toHaveValue(125);
    expect(screen.getByLabelText("Valor Real (Contratado)")).toHaveValue(125);

    await user.click(screen.getByRole("combobox", { name: /categoria/i }));
    await user.click(await screen.findByRole("option", { name: "Decoração" }));
    await user.click(screen.getByRole("button", { name: /criar despesa/i }));

    await waitFor(() => {
      expect(createdExpensePayload).toMatchObject({
        category: "cat-1",
        supplier: "sup-1",
        name: "Velas LED",
        estimated_amount: 125,
        actual_amount: 125,
      });
      expect(patchedItemPayload).toEqual({ expense: "exp-new" });
    });
  });
});
