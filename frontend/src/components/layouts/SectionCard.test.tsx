import { describe, expect, it } from "vitest";
import { ListChecks } from "lucide-react";

import { render, screen } from "@/test-utils";
import { SectionCard } from "./SectionCard";

describe("SectionCard", () => {
  it("renders header metadata, count badge, subHeader and content", () => {
    render(
      <SectionCard
        id="checklist-section"
        icon={ListChecks}
        title="Checklist Operacional"
        count={7}
        description="Acompanhe tarefas e prazos."
        headerAction={<button type="button">Ação</button>}
        subHeader={<div>Filtros</div>}
        footer={<div>Paginação</div>}
      >
        <p>Conteúdo principal</p>
      </SectionCard>,
    );

    expect(screen.getByRole("heading", { name: "Checklist Operacional" })).toBeInTheDocument();
    expect(screen.getByText("7")).toBeInTheDocument();
    expect(screen.getByText("Acompanhe tarefas e prazos.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ação" })).toBeInTheDocument();
    expect(screen.getByText("Filtros")).toBeInTheDocument();
    expect(screen.getByText("Conteúdo principal")).toBeInTheDocument();
    expect(screen.getByText("Paginação")).toBeInTheDocument();
  });
});
