import { memo } from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  useSchedulerTasksUpdate,
  getSchedulerTasksListQueryKey,
  getSchedulerTimelineCompressionGetQueryKey,
} from "@/api/generated/v1/endpoints/scheduler/scheduler";
import {
  getDashboardWeddingQueryKey,
  getDashboardSummaryQueryKey,
} from "@/api/generated/v1/endpoints/dashboard/dashboard";
import type { TaskOut } from "@/api/generated/v1/models/taskOut";
import type { TaskPatchIn } from "@/api/generated/v1/models/taskPatchIn";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";

import { EditTaskDialogView } from "./EditTaskDialogView";
import type { CreateTaskFormData } from "../../utils/validation";

export interface EditTaskDialogProps {
  task: TaskOut;
  weddingUuid: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess?: () => void;
}

/**
 * Container (Smart) para edição de item do checklist operacional.
 */
export const EditTaskDialog = memo(function EditTaskDialog({
  task,
  weddingUuid,
  open,
  onOpenChange,
  onSuccess,
}: EditTaskDialogProps) {
  const queryClient = useQueryClient();
  const { mutate, isPending } = useSchedulerTasksUpdate();

  const handleSubmit = (data: CreateTaskFormData) => {
    const payload: TaskPatchIn = {
      title: data.title.trim(),
      description: data.description?.trim() ?? "",
      priority: data.priority || "MEDIUM",
      due_date: data.due_date ? data.due_date : null,
    };

    mutate(
      { uuid: task.uuid, data: payload },
      createMutationCallbacks({
        successMsg: "Tarefa atualizada com sucesso!",
        fallbackErrorMsg: "Erro ao atualizar tarefa.",
        onSuccess: () => {
          queryClient.invalidateQueries({
            queryKey: getSchedulerTasksListQueryKey({ wedding_id: weddingUuid }),
          });
          queryClient.invalidateQueries({
            queryKey: getDashboardWeddingQueryKey(weddingUuid),
          });
          queryClient.invalidateQueries({
            queryKey: getDashboardSummaryQueryKey(),
          });
          queryClient.invalidateQueries({
            queryKey: getSchedulerTimelineCompressionGetQueryKey({
              wedding_id: weddingUuid,
            }),
          });
          onOpenChange(false);
          onSuccess?.();
        },
      }),
    );
  };

  return (
    <EditTaskDialogView
      task={task}
      open={open}
      onOpenChange={onOpenChange}
      onSubmit={handleSubmit}
      isPending={isPending}
    />
  );
});
