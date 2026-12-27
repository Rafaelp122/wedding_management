import { describe, expect, it, vi, beforeAll, beforeEach } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { ContractCreateExpenseFields } from "./ContractCreateExpenseFields";

// Polyfills for Radix UI Select in jsdom (missing browser APIs)
beforeAll(() => {
  Element.prototype.hasPointerCapture ??= () => false;
  Element.prototype.setPointerCapture ??= () => {};
  Element.prototype.releasePointerCapture ??= () => {};
  Element.prototype.scrollIntoView ??= () => {};
});

const mockCategories = [
  { uuid: "cat-1", name: "Decoração" },
  { uuid: "cat-2", name: "Buffet" },
  { uuid: "cat-3", name: "Música" },
];

function getTodayString(): string {
  return new Date().toLocaleDateString("sv");
}

describe("ContractCreateExpenseFields", () => {
  const onExpenseChange = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders checkbox checked by default with expense fields visible", () => {
    render(
      <ContractCreateExpenseFields
        categories={mockCategories}
        onExpenseChange={onExpenseChange}
      />,
    );

    const checkbox = screen.getByRole("checkbox", { name: /criar despesa/i });
    expect(checkbox).toBeInTheDocument();
    expect(checkbox).toBeChecked();
    expect(
      screen.getByText("Criar despesa a partir deste contrato"),
    ).toBeInTheDocument();
    expect(screen.getByText("Categoria da Despesa")).toBeInTheDocument();
    expect(screen.getByText("Nº de Parcelas")).toBeInTheDocument();
    expect(screen.getByText("Venc. 1ª Parcela")).toBeInTheDocument();
  });

  it("respects defaultChecked=false hiding additional fields", () => {
    render(
      <ContractCreateExpenseFields
        categories={mockCategories}
        defaultChecked={false}
        onExpenseChange={onExpenseChange}
      />,
    );

    const checkbox = screen.getByRole("checkbox", { name: /criar despesa/i });
    expect(checkbox).not.toBeChecked();
    expect(screen.queryByText("Categoria da Despesa")).not.toBeInTheDocument();
    expect(screen.queryByText("Nº de Parcelas")).not.toBeInTheDocument();
    expect(screen.queryByText("Venc. 1ª Parcela")).not.toBeInTheDocument();
  });

  it("hides and reveals additional fields when checkbox is toggled", async () => {
    const user = userEvent.setup();
    render(
      <ContractCreateExpenseFields
        categories={mockCategories}
        onExpenseChange={onExpenseChange}
      />,
    );

    const checkbox = screen.getByRole("checkbox", { name: /criar despesa/i });

    await user.click(checkbox);
    expect(onExpenseChange).toHaveBeenCalledWith(
      expect.objectContaining({ checked: false }),
    );
    expect(screen.queryByText("Categoria da Despesa")).not.toBeInTheDocument();

    onExpenseChange.mockClear();
    await user.click(checkbox);
    expect(onExpenseChange).toHaveBeenCalledWith(
      expect.objectContaining({ checked: true }),
    );
    expect(screen.getByText("Categoria da Despesa")).toBeInTheDocument();
    expect(screen.getByText("Nº de Parcelas")).toBeInTheDocument();
    expect(screen.getByText("Venc. 1ª Parcela")).toBeInTheDocument();
  });

  it("selecting a category calls onExpenseChange with correct uuid", async () => {
    const user = userEvent.setup();
    render(
      <ContractCreateExpenseFields
        categories={mockCategories}
        onExpenseChange={onExpenseChange}
      />,
    );

    await user.click(screen.getByRole("combobox"));
    const option = await screen.findByRole("option", { name: "Decoração" });
    await user.click(option);

    expect(onExpenseChange).toHaveBeenCalledWith(
      expect.objectContaining({ category: "cat-1", checked: true }),
    );
  });

  it("changing installments calls onExpenseChange with correct value", async () => {
    const user = userEvent.setup();
    render(
      <ContractCreateExpenseFields
        categories={mockCategories}
        onExpenseChange={onExpenseChange}
      />,
    );

    const input = screen.getByDisplayValue("1");
    await user.type(input, "5", {
      initialSelectionStart: 0,
      initialSelectionEnd: 1,
    });

    expect(onExpenseChange).toHaveBeenCalledWith(
      expect.objectContaining({ numInstallments: 5 }),
    );
  });

  it("clamps numInstallments to min 1", async () => {
    const user = userEvent.setup();
    render(
      <ContractCreateExpenseFields
        categories={mockCategories}
        onExpenseChange={onExpenseChange}
      />,
    );

    const input = screen.getByDisplayValue("1");
    await user.type(input, "-3", {
      initialSelectionStart: 0,
      initialSelectionEnd: 1,
    });

    expect(onExpenseChange).toHaveBeenCalledWith(
      expect.objectContaining({ numInstallments: 1 }),
    );
  });

  it("changing date calls onExpenseChange with correct date string", async () => {
    const user = userEvent.setup();
    render(
      <ContractCreateExpenseFields
        categories={mockCategories}
        onExpenseChange={onExpenseChange}
      />,
    );

    const dateInput = screen.getByDisplayValue(getTodayString());
    await user.clear(dateInput);
    await user.type(dateInput, "2026-06-15");

    expect(onExpenseChange).toHaveBeenCalledWith(
      expect.objectContaining({ firstDueDate: "2026-06-15" }),
    );
  });
});
