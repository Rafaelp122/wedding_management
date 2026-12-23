import { describe, expect, it, vi } from "vitest";

import { render, screen, userEvent } from "@/test-utils";
import { FilterChips } from "./FilterChips";

describe("FilterChips", () => {
  it("renders options with counts and emits onChange on click", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();

    render(
      <FilterChips
        ariaLabel="Filtrar tarefas"
        value="all"
        onChange={onChange}
        options={[
          { value: "all", label: "Todas", count: 5 },
          { value: "pending", label: "Pendentes", count: 3 },
          { value: "overdue", label: "Atrasadas", count: 1 },
        ]}
      />,
    );

    const allChip = screen.getByRole("button", { name: /todas/i });
    const pendingChip = screen.getByRole("button", { name: /pendentes/i });

    expect(allChip).toHaveAttribute("aria-pressed", "true");
    expect(pendingChip).toHaveAttribute("aria-pressed", "false");

    await user.click(pendingChip);
    expect(onChange).toHaveBeenCalledWith("pending");
  });
});
