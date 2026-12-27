import { CalendarClock, ListChecks, Plus } from "lucide-react";

import { TabSummaryBar, type TabSummaryItem } from "@/components/layouts";
import { Button } from "@/components/ui/button";
import { ConfirmDeleteDialog } from "@/components/ui/confirm-delete-dialog";
import { CompressedTimelineAlert } from "../CompressedTimelineAlert";
import { CreateEventDialog } from "../events/CreateEventDialog";
import { EditEventDialog } from "../events/EditEventDialog";
import { CreateTaskDialog } from "../tasks/CreateTaskDialog";
import { EditTaskDialog } from "../tasks/EditTaskDialog";
import { usePlanningView } from "../../hooks/usePlanningView";
import { ChecklistPanel } from "./ChecklistPanel";
import { TimelinePanel } from "./TimelinePanel";

interface WeddingPlanningTabProps {
  weddingUuid: string;
}

/**
 * Tela unificada de Planejamento (Smart Container, ADR-024).
 * Reúne Checklist Operacional e Cronograma de Eventos na mesma página,
 * com paginação server-side (6 itens por página) e altura fixa no desktop.
 */
export function WeddingPlanningTab({ weddingUuid }: WeddingPlanningTabProps) {
  const {
    tasks,
    isTasksLoading,
    isTasksFetching,
    tasksError,
    taskPagination,
    taskPaginationInfo,
    events,
    eventsTotalCount,
    isEventsLoading,
    isEventsFetching,
    eventsError,
    eventPagination,
    eventPaginationInfo,
    metrics,
    chipCounts,
    taskFilter,
    setTaskFilter,
    eventTypeFilter,
    setEventTypeFilter,
    highlightedTaskId,
    isUpdatingTask,
    isDeletingTask,
    isDeletingEvent,
    createTaskOpen,
    setCreateTaskOpen,
    editingTask,
    setEditingTask,
    deletingTask,
    setDeletingTask,
    createEventOpen,
    setCreateEventOpen,
    selectedEvent,
    setSelectedEvent,
    deletingEvent,
    setDeletingEvent,
    toggleTaskCompletion,
    handleConfirmDeleteTask,
    handleConfirmDeleteEvent,
    handleEventCreated,
    handleEventUpdated,
    invalidateTasks,
  } = usePlanningView(weddingUuid);

  const summaryItems: TabSummaryItem[] = [
    {
      id: "checklist",
      label: "Checklist",
      value: `${metrics.completedCount}/${metrics.totalCount}`,
      subtitle: `${metrics.progressPercentage}%`,
      progress: metrics.progressPercentage,
      icon: ListChecks,
    },
    {
      id: "overdue",
      label: "Atrasadas",
      value: metrics.overdueCount,
      tone: metrics.overdueCount > 0 ? "destructive" : "default",
    },
    {
      id: "events",
      label: "Próximos Eventos",
      value: metrics.upcomingEventsCount,
      icon: CalendarClock,
    },
  ];

  return (
    <div className="space-y-6">
      <CompressedTimelineAlert weddingUuid={weddingUuid} />

      <TabSummaryBar
        items={summaryItems}
        actions={
          <>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setCreateEventOpen(true)}
              className="gap-1.5 cursor-pointer"
            >
              <Plus className="size-4" />
              Evento
            </Button>
            <Button
              type="button"
              size="sm"
              onClick={() => setCreateTaskOpen(true)}
              className="gap-1.5 cursor-pointer"
            >
              <Plus className="size-4" />
              Tarefa
            </Button>
          </>
        }
        mobileJumpLinks={
          <>
            <Button asChild variant="ghost" size="sm" className="flex-1 h-8 text-xs">
              <a href="#planning-checklist-section">Ir para Checklist</a>
            </Button>
            <Button asChild variant="ghost" size="sm" className="flex-1 h-8 text-xs">
              <a href="#planning-timeline-section">Ir para Cronograma</a>
            </Button>
          </>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-7 min-w-0">
          <ChecklistPanel
            tasks={tasks}
            chipCounts={chipCounts}
            filter={taskFilter}
            onFilterChange={setTaskFilter}
            paginationInfo={taskPaginationInfo}
            isFetching={isTasksFetching}
            onPreviousPage={taskPagination.previousPage}
            onNextPage={taskPagination.nextPage}
            onGoToPage={taskPagination.goToPage}
            isLoading={isTasksLoading}
            error={tasksError}
            isUpdating={isUpdatingTask}
            highlightedTaskId={highlightedTaskId}
            onToggle={toggleTaskCompletion}
            onCreate={() => setCreateTaskOpen(true)}
            onEdit={setEditingTask}
            onDelete={setDeletingTask}
          />
        </div>

        <div className="lg:col-span-5 min-w-0">
          <TimelinePanel
            events={events}
            eventsTotalCount={eventsTotalCount}
            eventTypeFilter={eventTypeFilter}
            onEventTypeFilterChange={setEventTypeFilter}
            paginationInfo={eventPaginationInfo}
            isFetching={isEventsFetching}
            onPreviousPage={eventPagination.previousPage}
            onNextPage={eventPagination.nextPage}
            onGoToPage={eventPagination.goToPage}
            isLoading={isEventsLoading}
            error={eventsError}
            onCreate={() => setCreateEventOpen(true)}
            onSelect={setSelectedEvent}
            onDelete={setDeletingEvent}
          />
        </div>
      </div>

      <CreateTaskDialog
        weddingUuid={weddingUuid}
        open={createTaskOpen}
        onOpenChange={setCreateTaskOpen}
        onSuccess={invalidateTasks}
      />

      {editingTask ? (
        <EditTaskDialog
          task={editingTask}
          weddingUuid={weddingUuid}
          open={Boolean(editingTask)}
          onOpenChange={(open) => {
            if (!open) setEditingTask(null);
          }}
          onSuccess={invalidateTasks}
        />
      ) : null}

      <CreateEventDialog
        weddingUuid={weddingUuid}
        open={createEventOpen}
        onOpenChange={setCreateEventOpen}
        onSuccess={handleEventCreated}
      />

      {selectedEvent ? (
        <EditEventDialog
          event={selectedEvent}
          open={Boolean(selectedEvent)}
          onOpenChange={(open) => {
            if (!open) setSelectedEvent(null);
          }}
          onSuccess={handleEventUpdated}
          onDelete={(event) => {
            setSelectedEvent(null);
            setDeletingEvent(event);
          }}
        />
      ) : null}

      <ConfirmDeleteDialog
        open={Boolean(deletingTask)}
        onOpenChange={(open) => {
          if (!open) setDeletingTask(null);
        }}
        title="Excluir Tarefa"
        description={`Tem certeza que deseja excluir "${deletingTask?.title ?? ""}" do checklist?`}
        itemName={deletingTask?.title ?? ""}
        consequences={["Esta ação remove a tarefa permanentemente."]}
        onConfirm={handleConfirmDeleteTask}
        isPending={isDeletingTask}
      />

      <ConfirmDeleteDialog
        open={Boolean(deletingEvent)}
        onOpenChange={(open) => {
          if (!open) setDeletingEvent(null);
        }}
        title="Excluir Evento"
        description={`Tem certeza que deseja excluir "${deletingEvent?.title ?? ""}" do cronograma?`}
        itemName={deletingEvent?.title ?? ""}
        consequences={["Esta ação remove o compromisso permanentemente."]}
        onConfirm={handleConfirmDeleteEvent}
        isPending={isDeletingEvent}
      />
    </div>
  );
}
