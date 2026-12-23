import { describe, expect, it, vi } from "vitest";
import { http, HttpResponse } from "msw";

import type { TaskOut } from "@/api/generated/v1/models/taskOut";
import { server } from "@/mocks/server";
import { render, screen, userEvent, waitFor } from "@/test-utils";
import { EditTaskDialog } from "./EditTaskDialog";

const mockTask: TaskOut = {
  uuid: "task-1",
  company_id: "comp-1",
  wedding: "wed-1",
  title: "Contratar Buffet",
  description: "Comparar 3 propostas",
  due_date: "2027-01-15",
  priority: "HIGH",
  is_completed: false,
  completed_at: null,
  is_overdue: false,
  days_overdue: 0,
};

describe("EditTaskDialog", () => {
  it("prefills form and sends PATCH update on submit", async () => {
    let patchedBody: Record<string, unknown> | null = null;
    server.use(
      http.patch("*/api/v1/scheduler/tasks/task-1/", async ({ request }) => {
        patchedBody = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({
          ...mockTask,
          ...patchedBody,
        });
      }),
    );

    const onOpenChange = vi.fn();
    const onSuccess = vi.fn();
    const user = userEvent.setup();

    render(
      <EditTaskDialog
        task={mockTask}
        weddingUuid="wed-1"
        open={true}
        onOpenChange={onOpenChange}
        onSuccess={onSuccess}
      />,
    );

    const titleInput = screen.getByLabelText("Título");
    expect(titleInput).toHaveValue("Contratar Buffet");

    await user.clear(titleInput);
    await user.type(titleInput, "Contratar Buffet Premium");
    await user.click(screen.getByRole("button", { name: /salvar alterações/i }));

    await waitFor(() => {
      expect(patchedBody).toMatchObject({
        title: "Contratar Buffet Premium",
        priority: "HIGH",
      });
      expect(onOpenChange).toHaveBeenCalledWith(false);
      expect(onSuccess).toHaveBeenCalled();
    });
  });
});
