import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { EditBudgetCapDialog } from "./EditBudgetCapDialog";

describe("EditBudgetCapDialog", () => {
  it("renderiza campos, dispara edição, salvar e cancelar", async () => {
    const user = userEvent.setup();
    const onValueChange = vi.fn();
    const onCancel = vi.fn();
    const onSave = vi.fn();

    render(
      <EditBudgetCapDialog
        open={true}
        value="50000"
        isSaving={false}
        onValueChange={onValueChange}
        onCancel={onCancel}
        onSave={onSave}
      />,
    );

    const input = screen.getByLabelText("Teto estimado (R$)");
    await user.type(input, "0");
    expect(onValueChange).toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Salvar Teto" }));
    expect(onSave).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("desabilita ações enquanto salva e fecha via Escape", async () => {
    const user = userEvent.setup();
    const onCancel = vi.fn();
    const { rerender } = render(
      <EditBudgetCapDialog
        open={true}
        value="10000"
        isSaving={true}
        onValueChange={vi.fn()}
        onCancel={onCancel}
        onSave={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Cancelar" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Salvar Teto" })).toBeDisabled();

    rerender(
      <EditBudgetCapDialog
        open={true}
        value="10000"
        isSaving={false}
        onValueChange={vi.fn()}
        onCancel={onCancel}
        onSave={vi.fn()}
      />,
    );
    await user.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalled();
  });
});
