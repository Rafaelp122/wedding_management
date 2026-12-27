import { beforeEach, describe, expect, it, vi } from "vitest";
import { http, HttpResponse } from "msw";
import { render, screen, userEvent, waitFor } from "@/test-utils";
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
        let items = [supplierContract, plannerContract];
        if (type) items = items.filter((c) => c.contract_type === type);
        if (status) items = items.filter((c) => c.status === status);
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

  it("filters by contract type server-side when clicking chip", async () => {
    const user = userEvent.setup();
    render(<WeddingContractsTab weddingUuid={WEDDING_UUID} />);

    expect((await screen.findAllByText("Buffet Jardim")).length).toBeGreaterThanOrEqual(1);
    await user.click(screen.getByRole("button", { name: /^assessoria/i }));

    await waitFor(() => {
      expect(screen.queryByText("Buffet Jardim")).not.toBeInTheDocument();
    });
    expect(screen.getAllByText("Assessoria Completa").length).toBeGreaterThanOrEqual(1);
  });
});
