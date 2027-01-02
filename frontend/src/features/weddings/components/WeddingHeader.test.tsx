import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { WeddingHeader } from "./WeddingHeader";
import { createMockWedding } from "@/test-data";

const mockWedding = createMockWedding({
  groom_name: "João",
  bride_name: "Maria",
  location: "Fazenda Vila Rica",
  expected_guests: 150,
  total_budget: "75000",
  template: "beach_6m",
  status: "IN_PROGRESS",
});

describe("WeddingHeader", () => {
  it("renders h1 title, template, location, guests, budget and checklist", () => {
    render(
      <WeddingHeader
        wedding={mockWedding}
        displayDate="15 set. 2026"
        checklistPercentage={45}
        onEditClick={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("heading", { level: 1, name: "João & Maria" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Campestre")).toBeInTheDocument();
    expect(screen.getByText("Fazenda Vila Rica")).toBeInTheDocument();
    expect(screen.getByText("150 Convidados")).toBeInTheDocument();
    expect(screen.getByText("15 set. 2026")).toBeInTheDocument();
    expect(screen.getByText(/R\$\s*75\.000/)).toBeInTheDocument();
    expect(screen.getByText("45%")).toBeInTheDocument();
  });

  it("calls edit and cancel callbacks from the overflow menu", async () => {
    const onEditClick = vi.fn();
    const onCancelClick = vi.fn();
    const user = userEvent.setup();

    render(
      <WeddingHeader
        wedding={mockWedding}
        displayDate="15 set. 2026"
        checklistPercentage={45}
        onEditClick={onEditClick}
        onCancelClick={onCancelClick}
      />,
    );

    await user.click(
      screen.getByRole("button", { name: "Mais ações do casamento" }),
    );
    await user.click(screen.getByRole("menuitem", { name: "Editar dados" }));
    expect(onEditClick).toHaveBeenCalledTimes(1);

    await user.click(
      screen.getByRole("button", { name: "Mais ações do casamento" }),
    );
    await user.click(
      screen.getByRole("menuitem", { name: "Cancelar casamento" }),
    );
    expect(onCancelClick).toHaveBeenCalledTimes(1);
  });

  it("calls onCompleteClick when can_complete is true and disables otherwise", async () => {
    const onCompleteClick = vi.fn();
    const { rerender } = render(
      <WeddingHeader
        wedding={createMockWedding({ ...mockWedding, can_complete: true })}
        displayDate="01 jan. 2020"
        checklistPercentage={100}
        onEditClick={vi.fn()}
        onCompleteClick={onCompleteClick}
      />,
    );

    const completeBtn = screen.getByRole("button", { name: "Concluir" });
    expect(completeBtn).not.toBeDisabled();
    await userEvent.click(completeBtn);
    expect(onCompleteClick).toHaveBeenCalledTimes(1);

    rerender(
      <WeddingHeader
        wedding={createMockWedding({ ...mockWedding, can_complete: false })}
        displayDate="31 dez. 2099"
        checklistPercentage={10}
        onEditClick={vi.fn()}
        onCompleteClick={onCompleteClick}
      />,
    );
    expect(screen.getByRole("button", { name: "Concluir" })).toBeDisabled();
  });

  it("renders primary Reabrir button when status is CANCELED", async () => {
    const onReopenClick = vi.fn();
    render(
      <WeddingHeader
        wedding={createMockWedding({
          ...mockWedding,
          status: "CANCELED",
          allowed_transitions: ["IN_PROGRESS"],
        })}
        displayDate="15 set. 2026"
        checklistPercentage={30}
        onEditClick={vi.fn()}
        onReopenClick={onReopenClick}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Reabrir" }));
    expect(onReopenClick).toHaveBeenCalledTimes(1);
  });

  it("renders secondary reopen option in overflow menu when allowed", async () => {
    const onReopenClick = vi.fn();
    render(
      <WeddingHeader
        wedding={createMockWedding({
          ...mockWedding,
          status: "COMPLETED",
          allowed_transitions: ["IN_PROGRESS"],
        })}
        displayDate="15 set. 2026"
        checklistPercentage={100}
        onEditClick={vi.fn()}
        onReopenClick={onReopenClick}
      />,
    );

    await userEvent.click(
      screen.getByRole("button", { name: "Mais ações do casamento" }),
    );
    await userEvent.click(
      screen.getByRole("menuitem", { name: "Reabrir casamento" }),
    );
    expect(onReopenClick).toHaveBeenCalledTimes(1);
  });

  it("renders Efetivar Casamento button and contract item for PROPOSAL", async () => {
    const onPlannerContractClick = vi.fn();
    const onConvertToPlanningClick = vi.fn();
    const user = userEvent.setup();

    render(
      <WeddingHeader
        wedding={createMockWedding({ ...mockWedding, status: "PROPOSAL" })}
        displayDate="15 set. 2026"
        checklistPercentage={0}
        onEditClick={vi.fn()}
        onPlannerContractClick={onPlannerContractClick}
        onConvertToPlanningClick={onConvertToPlanningClick}
      />,
    );

    expect(screen.getByText("Proposta")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /efetivar casamento/i }));
    expect(onConvertToPlanningClick).toHaveBeenCalledTimes(1);

    await user.click(
      screen.getByRole("button", { name: "Mais ações do casamento" }),
    );
    await user.click(
      screen.getByRole("menuitem", { name: "Contrato da Assessoria" }),
    );
    expect(onPlannerContractClick).toHaveBeenCalledTimes(1);
  });
});
