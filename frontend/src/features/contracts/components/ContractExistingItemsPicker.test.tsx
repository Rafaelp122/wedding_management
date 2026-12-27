import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import { ContractExistingItemsPicker } from "./ContractExistingItemsPicker";

function makeItem(overrides: Partial<ItemOut> = {}): ItemOut {
  return {
    uuid: "item-1",
    wedding: "w-1",
    name: "Cadeiras Dior",
    description: "",
    quantity: 120,
    acquisition_status: "PENDING",
    procurement_status: "A_COTAR",
    scope_status: "INCLUDED",
    delivery_status: "PENDING",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

describe("ContractExistingItemsPicker", () => {
  it("renders nothing when there are no unlinked items", () => {
    render(
      <ContractExistingItemsPicker
        items={[]}
        selectedUuids={[]}
        onChange={vi.fn()}
      />,
    );

    expect(
      screen.queryByText("Vincular Itens Existentes (Logística)"),
    ).not.toBeInTheDocument();
  });

  it("renders unlinked items with quantity, procurement badge, and selected count", () => {
    render(
      <ContractExistingItemsPicker
        items={[
          makeItem({ uuid: "i-1", name: "Cadeiras Dior", quantity: 120 }),
          makeItem({
            uuid: "i-2",
            name: "Mesa de Doces",
            quantity: 1,
            procurement_status: "EM_COTACAO",
          }),
        ]}
        selectedUuids={["i-1"]}
        onChange={vi.fn()}
      />,
    );

    expect(
      screen.getByText("Vincular Itens Existentes (Logística)"),
    ).toBeInTheDocument();
    expect(screen.getByText("1 selecionado(s)")).toBeInTheDocument();
    expect(screen.getByText("Cadeiras Dior")).toBeInTheDocument();
    expect(screen.getByText("120x")).toBeInTheDocument();
    expect(screen.getByText("Mesa de Doces")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /cadeiras dior/i })).toBeChecked();
    expect(
      screen.getByRole("checkbox", { name: /mesa de doces/i }),
    ).not.toBeChecked();
  });

  it("toggles selection adding and removing item uuids", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const items = [
      makeItem({ uuid: "i-1", name: "Cadeiras Dior" }),
      makeItem({ uuid: "i-2", name: "Toalhas de Mesa" }),
    ];

    const { rerender } = render(
      <ContractExistingItemsPicker
        items={items}
        selectedUuids={[]}
        onChange={onChange}
      />,
    );

    await user.click(screen.getByRole("checkbox", { name: /cadeiras dior/i }));
    expect(onChange).toHaveBeenCalledWith(["i-1"]);

    rerender(
      <ContractExistingItemsPicker
        items={items}
        selectedUuids={["i-1", "i-2"]}
        onChange={onChange}
      />,
    );

    await user.click(screen.getByRole("checkbox", { name: /cadeiras dior/i }));
    expect(onChange).toHaveBeenLastCalledWith(["i-2"]);
  });
});
