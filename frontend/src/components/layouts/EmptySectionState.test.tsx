import { describe, expect, it } from "vitest";
import { Calendar } from "lucide-react";

import { render, screen } from "@/test-utils";
import { EmptySectionState } from "./EmptySectionState";

describe("EmptySectionState", () => {
  it("renders title, description and action CTA", () => {
    render(
      <EmptySectionState
        icon={Calendar}
        title="Nenhum evento agendado"
        description="Adicione reuniões ou marcos importantes."
        action={<button type="button">Novo Evento</button>}
      />,
    );

    expect(screen.getByText("Nenhum evento agendado")).toBeInTheDocument();
    expect(screen.getByText("Adicione reuniões ou marcos importantes.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /novo evento/i })).toBeInTheDocument();
  });
});
