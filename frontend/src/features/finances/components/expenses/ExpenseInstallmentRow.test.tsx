import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@/test-utils";
import { createMockInstallment } from "@/test-data";
import { ExpenseInstallmentRow } from "@/features/finances/components/expenses/ExpenseInstallmentRow";
import type { InstallmentOut } from "@/api/generated/v1/models/installmentOut";
import { format } from "date-fns";
import { ptBR } from "date-fns/locale";


function renderRow(installment: InstallmentOut, isPaying = false) {
  const onTogglePayment = vi.fn();
  render(
    <table>
      <tbody>
        <ExpenseInstallmentRow
          installment={installment}
          isPaying={isPaying}
          onTogglePayment={onTogglePayment}
        />
      </tbody>
    </table>,
  );
  return { onTogglePayment };
}

describe("ExpenseInstallmentRow", () => {
  it("renders installment number correctly", () => {
    renderRow(createMockInstallment({ installment_number: 3 }));
    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("renders formatted amount with R$", () => {
    renderRow(createMockInstallment({ amount: "1500.50" }));
    expect(screen.getByText("R$ 1.500,50")).toBeInTheDocument();
  });

  it("renders formatted date (dd/MM/yyyy)", () => {
    const dueDate = "2026-06-15";
    renderRow(createMockInstallment({ due_date: dueDate }));
    const expectedDate = format(new Date(dueDate), "dd/MM/yyyy", {
      locale: ptBR,
    });
    expect(screen.getByText(expectedDate)).toBeInTheDocument();
  });

  describe("status badge", () => {
    it("shows PAID badge with Check icon and 'Pago' label", () => {
      renderRow(createMockInstallment({ status: "PAID" }));
      const badge = screen.getByText("Pago");
      expect(badge).toBeInTheDocument();
      // The Badge renders as a div — Check icon should be inside it
      const svg = badge.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });

    it("shows PENDING badge with Clock icon and 'Pendente' label", () => {
      renderRow(createMockInstallment({ status: "PENDING" }));
      const badge = screen.getByText("Pendente");
      expect(badge).toBeInTheDocument();
      const svg = badge.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });

    it("shows OVERDUE badge with AlertTriangle icon and 'Atrasado' label", () => {
      renderRow(createMockInstallment({ status: "OVERDUE" }));
      const badge = screen.getByText("Atrasado");
      expect(badge).toBeInTheDocument();
      const svg = badge.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });
  });

  describe("toggle payment button", () => {
    it('shows "Desmarcar" button with destructive variant when status is PAID', () => {
      renderRow(createMockInstallment({ status: "PAID" }));
      const button = screen.getByRole("button", { name: /desmarcar/i });
      expect(button).toBeInTheDocument();
      // destructive variant adds a class with "destructive"
      expect(button.className).toContain("destructive");
    });

    it('shows "Marcar como Pago" button with outline variant when status is PENDING', () => {
      renderRow(createMockInstallment({ status: "PENDING" }));
      const button = screen.getByRole("button", { name: /marcar como pago/i });
      expect(button).toBeInTheDocument();
      // outline variant adds a class with "outline"
      expect(button.className).toContain("outline");
    });

    it("is disabled when isPaying is true", () => {
      renderRow(createMockInstallment({ status: "PENDING" }), true);
      const button = screen.getByRole("button", { name: /marcar como pago/i });
      expect(button).toBeDisabled();
    });

    it("is enabled when isPaying is false", () => {
      renderRow(createMockInstallment({ status: "PENDING" }), false);
      const button = screen.getByRole("button", { name: /marcar como pago/i });
      expect(button).toBeEnabled();
    });

    it('calls onTogglePayment with (uuid, false) when clicking "Marcar como Pago"', async () => {
      const { onTogglePayment } = renderRow(
        createMockInstallment({ uuid: "inst-test", status: "PENDING" }),
      );
      const { userEvent } = await import("@/test-utils");
      const button = screen.getByRole("button", { name: /marcar como pago/i });
      await userEvent.click(button);
      expect(onTogglePayment).toHaveBeenCalledWith("inst-test", false);
    });

    it('calls onTogglePayment with (uuid, true) when clicking "Desmarcar"', async () => {
      const { onTogglePayment } = renderRow(
        createMockInstallment({ uuid: "inst-test-2", status: "PAID" }),
      );
      const { userEvent } = await import("@/test-utils");
      const button = screen.getByRole("button", { name: /desmarcar/i });
      await userEvent.click(button);
      expect(onTogglePayment).toHaveBeenCalledWith("inst-test-2", true);
    });
  });

  describe("inline installment adjustment", () => {
    it("allows starting, canceling, editing and saving installment adjustments", async () => {
      const { userEvent } = await import("@/test-utils");
      const user = userEvent.setup();
      const onAdjust = vi.fn().mockResolvedValue(undefined);
      const installment = createMockInstallment({
        uuid: "inst-adj",
        installment_number: 2,
        amount: "500.00",
        due_date: "2026-08-10",
        status: "PENDING",
      });

      render(
        <table>
          <tbody>
            <ExpenseInstallmentRow
              installment={installment}
              isPaying={false}
              onTogglePayment={vi.fn()}
              onAdjust={onAdjust}
            />
          </tbody>
        </table>,
      );

      // Abrir e cancelar edição
      await user.click(screen.getByRole("button", { name: "Ajustar parcela 2" }));
      const amountInput = screen.getByLabelText("Valor da parcela 2");
      const dateInput = screen.getByLabelText("Vencimento da parcela 2");
      await user.clear(amountInput);
      await user.type(amountInput, "600.00");
      await user.click(screen.getByRole("button", { name: "Cancelar ajuste da parcela" }));
      expect(onAdjust).not.toHaveBeenCalled();

      // Editar e salvar
      await user.click(screen.getByRole("button", { name: "Ajustar parcela 2" }));
      await user.clear(screen.getByLabelText("Valor da parcela 2"));
      await user.type(screen.getByLabelText("Valor da parcela 2"), "750.50");
      await user.clear(screen.getByLabelText("Vencimento da parcela 2"));
      await user.type(screen.getByLabelText("Vencimento da parcela 2"), "2026-09-15");
      expect(dateInput).not.toBeInTheDocument();
      await user.click(screen.getByRole("button", { name: "Salvar ajuste da parcela" }));

      expect(onAdjust).toHaveBeenCalledWith("inst-adj", {
        amount: "750.50",
        due_date: "2026-09-15",
      });
    });

    it("falls back to raw status label when status is unknown", () => {
      renderRow(
        createMockInstallment({
          status: "UNKNOWN_STATUS" as InstallmentOut["status"],
        }),
      );
      expect(screen.getByText("UNKNOWN_STATUS")).toBeInTheDocument();
    });
  });
});
