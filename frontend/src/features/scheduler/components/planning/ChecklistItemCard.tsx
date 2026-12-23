import { memo } from "react";
import { Calendar, CheckCircle2, MoreHorizontal, Pencil, Trash2 } from "lucide-react";

import type { TaskOut } from "@/api/generated/v1/models/taskOut";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { formatDateBR } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import {
  PRIORITY_BADGE_CLASSES,
  PRIORITY_LABELS,
} from "../../utils/planning-helpers";

export interface ChecklistItemCardProps {
  task: TaskOut;
  isUpdating: boolean;
  isHighlighted?: boolean;
  onToggle: (uuid: string, currentStatus: boolean) => void;
  onEdit: (task: TaskOut) => void;
  onDelete: (task: TaskOut) => void;
}

/**
 * Card compacto de item de checklist operacional (Dumb, mobile-friendly).
 */
export const ChecklistItemCard = memo(function ChecklistItemCard({
  task,
  isUpdating,
  isHighlighted = false,
  onToggle,
  onEdit,
  onDelete,
}: ChecklistItemCardProps) {
  const priorityLabel = task.priority ? PRIORITY_LABELS[task.priority] : undefined;
  const isOverdue = Boolean(task.is_overdue && !task.is_completed);

  return (
    <div
      id={`planning-task-${task.uuid}`}
      className={cn(
        "group flex items-start gap-3 rounded-lg border bg-background p-3.5 transition-colors min-w-0",
        task.is_completed && "bg-muted/40 border-border/70",
        isOverdue && "border-destructive/40 bg-destructive/5",
        isHighlighted && "ring-2 ring-primary ring-offset-2",
      )}
    >
      <Checkbox
        id={`task-${task.uuid}`}
        checked={task.is_completed}
        disabled={isUpdating}
        onCheckedChange={() => onToggle(task.uuid, task.is_completed)}
        className="mt-0.5 size-4.5 shrink-0"
      />

      <div className="flex-1 min-w-0 space-y-1.5">
        <div className="flex items-start justify-between gap-2 min-w-0">
          <div className="flex flex-wrap items-center gap-1.5 min-w-0">
            <label
              htmlFor={`task-${task.uuid}`}
              className={cn(
                "text-sm font-medium leading-snug break-words cursor-pointer",
                task.is_completed && "line-through text-muted-foreground",
              )}
            >
              {task.title}
            </label>

            {priorityLabel ? (
              <Badge
                variant="outline"
                className={cn(
                  "text-[11px] font-medium px-2 py-0 rounded-full",
                  PRIORITY_BADGE_CLASSES[task.priority ?? "MEDIUM"],
                )}
              >
                {priorityLabel}
              </Badge>
            ) : null}

            {isOverdue ? (
              <Badge
                variant="destructive"
                className="text-[11px] font-medium px-2 py-0 rounded-full"
              >
                Atrasada ({task.days_overdue}{" "}
                {task.days_overdue === 1 ? "dia" : "dias"})
              </Badge>
            ) : null}
          </div>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="size-8 -mt-1 -mr-1.5 shrink-0 text-muted-foreground hover:text-foreground cursor-pointer"
                aria-label={`Ações para ${task.title}`}
              >
                <MoreHorizontal className="size-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem
                onClick={() => onEdit(task)}
                className="cursor-pointer"
              >
                <Pencil className="mr-2 size-4" />
                Editar
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={() => onDelete(task)}
                className="text-destructive focus:text-destructive cursor-pointer"
              >
                <Trash2 className="mr-2 size-4" />
                Excluir
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>

        {task.description ? (
          <p
            className={cn(
              "text-xs text-muted-foreground leading-relaxed line-clamp-2",
              task.is_completed && "line-through opacity-75",
            )}
          >
            {task.description}
          </p>
        ) : null}

        {(task.due_date || (task.is_completed && task.completed_at)) ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground font-mono pt-0.5">
            {task.due_date ? (
              <span className="inline-flex items-center gap-1">
                <Calendar className="size-3 shrink-0" aria-hidden="true" />
                Prazo: {formatDateBR(task.due_date)}
              </span>
            ) : null}
            {task.is_completed && task.completed_at ? (
              <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400">
                <CheckCircle2 className="size-3 shrink-0" aria-hidden="true" />
                Concluída em: {formatDateBR(task.completed_at)}
              </span>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
});
