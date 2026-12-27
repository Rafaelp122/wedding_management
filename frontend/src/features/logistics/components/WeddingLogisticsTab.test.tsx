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
        let items = [activeItem, discardedItem];
        if (scope) items = items.filter((i) => i.scope_status === scope);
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

    // Filtra apenas descartados e abre menu de ações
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
});
