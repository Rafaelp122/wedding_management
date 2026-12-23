import { memo } from "react";
import { AlertCircle, ListChecks, Plus } from "lucide-react";

import type { TaskOut } from "@/api/generated/v1/models/taskOut";
import { DataPagination } from "@/components/data-pagination";
import {
  EmptySectionState,
  FilterChips,
  SectionCard,
  type FilterChipOption,
} from "@/components/layouts";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { PaginationInfo } from "@/hooks/use-pagination";
import type {
  TaskChipCounts,
  TaskFilter,
} from "../../utils/planning-helpers";
import { ChecklistItemCard } from "./ChecklistItemCard";

export interface ChecklistPanelProps {
  tasks: TaskOut[];
  chipCounts: TaskChipCounts;
  filter: TaskFilter;
  onFilterChange: (filter: TaskFilter) => void;
  paginationInfo: PaginationInfo;
  isFetching: boolean;
  onPreviousPage: () => void;
  onNextPage: () => void;
  onGoToPage: (page: number) => void;
  isLoading: boolean;
  error: unknown;
  isUpdating: boolean;
  highlightedTaskId?: string | null;
  onToggle: (uuid: string, currentStatus: boolean) => void;
  onCreate: () => void;
  onEdit: (task: TaskOut) => void;
  onDelete: (task: TaskOut) => void;
}

/**
 * Painel apresentacional (Dumb) do Checklist Operacional na aba unificada.
 * Altura travada apenas no desktop (``lg:h-[580px]``), mantendo fluxo natural no mobile.
 */
export const ChecklistPanel = memo(function ChecklistPanel({
  tasks,
  chipCounts,
  filter,
  onFilterChange,
  paginationInfo,
  isFetching,
  onPreviousPage,
  onNextPage,
  onGoToPage,
  isLoading,
  error,
  isUpdating,
  highlightedTaskId,
  onToggle,
  onCreate,
  onEdit,
  onDelete,
}: ChecklistPanelProps) {
  const hasAnyTask = chipCounts.all > 0 || tasks.length > 0;

  const chipOptions: FilterChipOption<TaskFilter>[] = [
    { value: "all", label: "Todas", count: chipCounts.all },
    { value: "pending", label: "Pendentes", count: chipCounts.pending },
    { value: "overdue", label: "Atrasadas", count: chipCounts.overdue },
    { value: "completed", label: "Concluídas", count: chipCounts.completed },
  ];

  const subHeader = hasAnyTask ? (
    <FilterChips
      ariaLabel="Filtrar tarefas do checklist"
      options={chipOptions}
      value={filter}
      onChange={onFilterChange}
    />
  ) : undefined;

  const footer =
    !isLoading && !error && paginationInfo.totalCount > 0 ? (
      <DataPagination
        compact
        from={paginationInfo.from}
        to={paginationInfo.to}
        totalCount={paginationInfo.totalCount}
        totalPages={paginationInfo.totalPages}
        currentPage={paginationInfo.page}
        hasPrevious={paginationInfo.hasPrevious}
        hasNext={paginationInfo.hasNext}
        isFetching={isFetching}
        onPrevious={onPreviousPage}
        onNext={onNextPage}
        onGoToPage={onGoToPage}
      />
    ) : undefined;

  return (
    <SectionCard
      id="planning-checklist-section"
      icon={ListChecks}
      title="Checklist Operacional"
      count={chipCounts.all}
      description="Tarefas práticas do casamento organizadas por pendência e prazo."
      subHeader={subHeader}
      footer={footer}
      className="lg:h-[580px]"
      contentClassName="lg:overflow-y-auto"
    >
      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-20 w-full rounded-lg" />
          <Skeleton className="h-20 w-full rounded-lg" />
          <Skeleton className="h-20 w-full rounded-lg" />
        </div>
      ) : error ? (
        <Alert variant="destructive">
          <AlertCircle className="size-4" />
          <AlertDescription>
            Não foi possível carregar o checklist deste casamento.
          </AlertDescription>
        </Alert>
      ) : !hasAnyTask ? (
        <EmptySectionState
          icon={ListChecks}
          title="Nenhuma tarefa registrada"
          description="Adicione itens para acompanhar entregas e prazos deste casamento."
          action={
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onCreate}
              className="gap-1.5 cursor-pointer"
            >
              <Plus className="size-4" />
              Adicionar Tarefa
            </Button>
          }
        />
      ) : tasks.length === 0 ? (
        <EmptySectionState
          variant="compact"
          title="Nenhuma tarefa neste filtro"
          description="Altere o filtro acima para visualizar outras tarefas."
          action={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onFilterChange("all")}
              className="cursor-pointer"
            >
              Mostrar todas
            </Button>
          }
        />
      ) : (
        <div className="space-y-2.5">
          {tasks.map((task) => (
            <ChecklistItemCard
              key={task.uuid}
              task={task}
              isUpdating={isUpdating}
              isHighlighted={highlightedTaskId === task.uuid}
              onToggle={onToggle}
              onEdit={onEdit}
              onDelete={onDelete}
            />
          ))}
        </div>
      )}
    </SectionCard>
  );
});
