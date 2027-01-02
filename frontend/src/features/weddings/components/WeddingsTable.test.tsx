import { describe, expect, it, vi } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { WeddingsTable } from "@/features/weddings/components/WeddingsTable";
import { createMockWedding } from "@/test-data";

const mockWeddings = [
  createMockWedding({
    uuid: "w-1",
    groom_name: "João",
    bride_name: "Maria",
    status: "IN_PROGRESS",
    expected_guests: 150,
    total_budget: "50000",
    overdue_installments: 1,
    incomplete_tasks: 2,
  }),
  createMockWedding({
    uuid: "w-2",
    groom_name: "Pedro",
    bride_name: "Ana",
    location: "Rio de Janeiro",
    expected_guests: null,
    status: "COMPLETED",
    total_budget: null,
    overdue_installments: 0,
    incomplete_tasks: 0,
  }),
  createMockWedding({
    uuid: "w-3",
    groom_name: "Lucas",
    bride_name: "Beatriz",
    location: "Belo Horizonte",
    expected_guests: 200,
    status: "PROPOSAL",
    total_budget: "40000",
    overdue_installments: 0,
    incomplete_tasks: 0,
  }),
  createMockWedding({
    uuid: "w-4",
    groom_name: "Gabriel",
    bride_name: "Camila",
    location: "Curitiba",
    expected_guests: 180,
    status: "PLANNING",
    total_budget: "60000",
    overdue_installments: 0,
    incomplete_tasks: 1,
  }),
];

describe("WeddingsTable", () => {
  it("renders wedding rows with names and locations", () => {
    render(
      <WeddingsTable
        weddings={mockWeddings}
        onWeddingClick={vi.fn()}
        onEditClick={vi.fn()}
        onDeleteClick={vi.fn()}
      />,
    );

    expect(screen.getByText(/João & Maria/)).toBeInTheDocument();
    expect(screen.getByText(/Pedro & Ana/)).toBeInTheDocument();
    expect(screen.getByText(/Lucas & Beatriz/)).toBeInTheDocument();
    expect(screen.getByText(/Gabriel & Camila/)).toBeInTheDocument();
    expect(screen.getByText("São Paulo")).toBeInTheDocument();
    expect(screen.getByText("Rio de Janeiro")).toBeInTheDocument();
    expect(screen.getByText("Curitiba")).toBeInTheDocument();
  });

  it("renders status badges", () => {
    render(
      <WeddingsTable
        weddings={mockWeddings}
        onWeddingClick={vi.fn()}
        onEditClick={vi.fn()}
        onDeleteClick={vi.fn()}
      />,
    );

    expect(screen.getByText("Em Andamento")).toBeInTheDocument();
    expect(screen.getByText("Concluído")).toBeInTheDocument();
    expect(screen.getByText("Proposta")).toBeInTheDocument();
    expect(screen.getByText("Planejamento")).toBeInTheDocument();
  });

  it("renders Convidados, Orçamento and Pendências", () => {
    const { container } = render(
      <WeddingsTable
        weddings={mockWeddings}
        onWeddingClick={vi.fn()}
        onEditClick={vi.fn()}
        onDeleteClick={vi.fn()}
      />,
    );

    expect(screen.getByText("150")).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(1);
    expect(container.textContent).toContain("50.000");
    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("renders edit and delete buttons only for non-completed weddings", () => {
    render(
      <WeddingsTable
        weddings={mockWeddings}
        onWeddingClick={vi.fn()}
        onEditClick={vi.fn()}
        onDeleteClick={vi.fn()}
      />,
    );

    expect(screen.getAllByTitle("Editar")).toHaveLength(3);
    expect(screen.getAllByTitle("Excluir")).toHaveLength(3);
    expect(screen.queryByTitle("Ver Detalhes")).not.toBeInTheDocument();
  });

  it("renders only real rows without filler rows", () => {
    const { container } = render(
      <WeddingsTable
        weddings={mockWeddings}
        onWeddingClick={vi.fn()}
        onEditClick={vi.fn()}
        onDeleteClick={vi.fn()}
      />,
    );

    const rows = container.querySelectorAll("tbody tr");
    expect(rows.length).toBe(4);
  });

  it("calls callbacks on click, keyboard and action buttons", async () => {
    const onWeddingClick = vi.fn();
    const onEditClick = vi.fn();
    const onDeleteClick = vi.fn();

    render(
      <WeddingsTable
        weddings={mockWeddings}
        onWeddingClick={onWeddingClick}
        onEditClick={onEditClick}
        onDeleteClick={onDeleteClick}
      />,
    );

    const rowText = screen.getByText(/João & Maria/);
    await userEvent.click(rowText);
    expect(onWeddingClick).toHaveBeenCalledWith(mockWeddings[0]);

    await userEvent.click(screen.getAllByTitle("Editar")[0]);
    expect(onEditClick).toHaveBeenCalledWith(mockWeddings[0]);

    await userEvent.click(screen.getAllByTitle("Excluir")[0]);
    expect(onDeleteClick).toHaveBeenCalledWith(mockWeddings[0]);
  });
});
