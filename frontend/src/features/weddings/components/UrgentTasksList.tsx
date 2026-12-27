import { memo } from "react";
import { ChevronRight, Heart } from "lucide-react";
import type { WeddingDashboardOut } from "@/api/generated/v1/models/weddingDashboardOut";
import { EmptySectionState } from "@/components/layouts";

type UrgentTask = NonNullable<WeddingDashboardOut["urgent_tasks"]>[number];

interface UrgentTasksListProps {
  tasks: UrgentTask[];
  onTaskClick?: (taskUuid: string) => void;
}

export const UrgentTasksList = memo(function UrgentTasksList({
  tasks,
  onTaskClick,
}: UrgentTasksListProps) {
  if (tasks.length === 0) {
    return (
      <EmptySectionState
        icon={Heart}
        title="Tudo em dia por aqui!"
        description="Nenhuma tarefa urgente pendente no momento."
        variant="compact"
      />
    );
  }

  return (
    <div className="space-y-3">
      {tasks.map((task) => {
        const content = (
          <>
            <div className="mt-0.5 shrink-0">
              <div className="size-4 rounded border-2 border-destructive/40 bg-background" />
            </div>
            <div className="min-w-0 flex-1 text-left">
              <p className="text-sm font-medium text-foreground truncate">
                {task.title}
              </p>
              <p className="text-xs text-destructive mt-0.5 font-medium">
                Prioridade: Alta
              </p>
            </div>
            {onTaskClick ? (
              <ChevronRight
                className="size-4 text-muted-foreground shrink-0 self-center"
                aria-hidden="true"
              />
            ) : null}
          </>
        );

        if (onTaskClick) {
          return (
            <button
              key={task.uuid}
              type="button"
              onClick={() => onTaskClick(task.uuid)}
              className="w-full flex items-start gap-3 p-3.5 rounded-lg border border-destructive/20 bg-destructive/5 hover:bg-destructive/10 transition-colors cursor-pointer"
            >
              {content}
            </button>
          );
        }

        return (
          <div
            key={task.uuid}
            className="flex items-start gap-3 p-3.5 rounded-lg border border-destructive/20 bg-destructive/5"
          >
            {content}
          </div>
        );
      })}
    </div>
  );
});
