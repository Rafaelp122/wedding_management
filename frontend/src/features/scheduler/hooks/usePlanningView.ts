import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";

import {
  getSchedulerEventsListQueryKey,
  getSchedulerPlanningSummaryGetQueryKey,
  getSchedulerTasksListQueryKey,
  getSchedulerTimelineCompressionGetQueryKey,
  useSchedulerEventsDelete,
  useSchedulerEventsList,
  useSchedulerPlanningSummaryGet,
  useSchedulerTasksComplete,
  useSchedulerTasksDelete,
  useSchedulerTasksList,
  useSchedulerTasksRead,
  useSchedulerTasksReopen,
} from "@/api/generated/v1/endpoints/scheduler/scheduler";
import {
  getDashboardSummaryQueryKey,
  getDashboardWeddingQueryKey,
} from "@/api/generated/v1/endpoints/dashboard/dashboard";
import type { EventOut } from "@/api/generated/v1/models/eventOut";
import type { SchedulerEventsListEventType } from "@/api/generated/v1/models/schedulerEventsListEventType";
import type { SchedulerTasksListStatus } from "@/api/generated/v1/models/schedulerTasksListStatus";
import type { TaskOut } from "@/api/generated/v1/models/taskOut";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";
import {
  buildPlanningMetricsFromSummary,
  type EventTypeFilter,
  type TaskFilter,
} from "../utils/planning-helpers";

export const PLANNING_PAGE_SIZE = 6;

/**
 * Hook orquestrador (Smart) da aba unificada de Planejamento (ADR-024)
 * com paginação e filtros server-side independentes para Checklist e Cronograma.
 */
export function usePlanningView(weddingUuid: string) {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const taskIdParam = searchParams.get("task_id");
  const openedTaskIdRef = useRef<string | null>(null);

  const [taskFilter, setTaskFilter] = useState<TaskFilter>("all");
  const [eventTypeFilter, setEventTypeFilter] = useState<EventTypeFilter>("all");
  const [highlightedTaskId, setHighlightedTaskId] = useState<string | null>(null);

  const [createTaskOpen, setCreateTaskOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<TaskOut | null>(null);
  const [deletingTask, setDeletingTask] = useState<TaskOut | null>(null);

  const [createEventOpen, setCreateEventOpen] = useState(false);
  const [selectedEvent, setSelectedEvent] = useState<EventOut | null>(null);
  const [deletingEvent, setDeletingEvent] = useState<EventOut | null>(null);

  const taskPagination = usePagination(PLANNING_PAGE_SIZE);
  const eventPagination = usePagination(PLANNING_PAGE_SIZE);
  const {
    page: taskPage,
    goToPage: goToTaskPage,
    resetPage: resetTaskPage,
  } = taskPagination;
  const {
    page: eventPage,
    goToPage: goToEventPage,
    resetPage: resetEventPage,
  } = eventPagination;

  const handleTaskFilterChange = useCallback(
    (nextFilter: TaskFilter) => {
      setTaskFilter(nextFilter);
      resetTaskPage();
    },
    [resetTaskPage],
  );

  const handleEventTypeFilterChange = useCallback(
    (nextType: EventTypeFilter) => {
      setEventTypeFilter(nextType);
      resetEventPage();
    },
    [resetEventPage],
  );

  const { data: summaryResponse } = useSchedulerPlanningSummaryGet(
    { wedding_id: weddingUuid },
    { query: { enabled: Boolean(weddingUuid) } },
  );

  const {
    data: tasksResponse,
    isLoading: isTasksLoading,
    isFetching: isTasksFetching,
    error: tasksError,
  } = useSchedulerTasksList({
    wedding_id: weddingUuid,
    limit: taskPagination.limit,
    offset: taskPagination.offset,
    ...(taskFilter !== "all"
      ? { status: taskFilter as SchedulerTasksListStatus }
      : {}),
  });

  const {
    data: eventsResponse,
    isLoading: isEventsLoading,
    isFetching: isEventsFetching,
    error: eventsError,
  } = useSchedulerEventsList({
    wedding_id: weddingUuid,
    limit: eventPagination.limit,
    offset: eventPagination.offset,
    ...(eventTypeFilter !== "all"
      ? { event_type: eventTypeFilter as SchedulerEventsListEventType }
      : {}),
  });

  const tasks = useMemo(
    () => tasksResponse?.data?.items ?? [],
    [tasksResponse],
  );
  const tasksFilteredCount = tasksResponse?.data?.count ?? 0;

  const events = useMemo(
    () => eventsResponse?.data?.items ?? [],
    [eventsResponse],
  );
  const eventsFilteredCount = eventsResponse?.data?.count ?? 0;

  const { metrics, chipCounts, eventsTotalCount } = useMemo(
    () => buildPlanningMetricsFromSummary(summaryResponse?.data),
    [summaryResponse],
  );

  const taskPaginationInfo = useMemo(
    () =>
      getPaginationInfo(
        taskPagination.page,
        taskPagination.pageSize,
        tasksFilteredCount,
      ),
    [taskPagination.page, taskPagination.pageSize, tasksFilteredCount],
  );

  const eventPaginationInfo = useMemo(
    () =>
      getPaginationInfo(
        eventPagination.page,
        eventPagination.pageSize,
        eventsFilteredCount,
      ),
    [eventPagination.page, eventPagination.pageSize, eventsFilteredCount],
  );

  // Mantém a página válida caso o último item da última página seja removido/filtrado
  useEffect(() => {
    if (
      !isTasksLoading &&
      !isTasksFetching &&
      taskPage > taskPaginationInfo.totalPages
    ) {
      goToTaskPage(taskPaginationInfo.totalPages);
    }
  }, [
    isTasksLoading,
    isTasksFetching,
    taskPage,
    goToTaskPage,
    taskPaginationInfo.totalPages,
  ]);

  useEffect(() => {
    if (
      !isEventsLoading &&
      !isEventsFetching &&
      eventPage > eventPaginationInfo.totalPages
    ) {
      goToEventPage(eventPaginationInfo.totalPages);
    }
  }, [
    isEventsLoading,
    isEventsFetching,
    eventPage,
    goToEventPage,
    eventPaginationInfo.totalPages,
  ]);

  const foundTaskInPage = taskIdParam
    ? tasks.find((task) => task.uuid === taskIdParam)
    : undefined;

  const shouldFetchDeepLinkedTask = Boolean(
    taskIdParam &&
      openedTaskIdRef.current !== taskIdParam &&
      !foundTaskInPage,
  );

  const { data: fetchedTaskResponse } = useSchedulerTasksRead(
    taskIdParam ?? "",
    { query: { enabled: shouldFetchDeepLinkedTask } },
  );

  // Abre/destaca a tarefa indicada via deep link (?task_id=...) mesmo fora da página 1
  useEffect(() => {
    if (!taskIdParam || openedTaskIdRef.current === taskIdParam) {
      return;
    }
    const targetTask = foundTaskInPage ?? fetchedTaskResponse?.data;
    if (targetTask) {
      setHighlightedTaskId(targetTask.uuid);
      setEditingTask(targetTask);
      openedTaskIdRef.current = taskIdParam;
    }
  }, [taskIdParam, foundTaskInPage, fetchedTaskResponse]);

  const invalidateTasks = useCallback(() => {
    queryClient.invalidateQueries({
      queryKey: getSchedulerTasksListQueryKey(),
    });
    queryClient.invalidateQueries({
      queryKey: getSchedulerPlanningSummaryGetQueryKey(),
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
  }, [queryClient, weddingUuid]);

  const invalidateEvents = useCallback(() => {
    queryClient.invalidateQueries({
      queryKey: getSchedulerEventsListQueryKey(),
    });
    queryClient.invalidateQueries({
      queryKey: getSchedulerPlanningSummaryGetQueryKey(),
    });
    queryClient.invalidateQueries({
      queryKey: getDashboardSummaryQueryKey(),
    });
  }, [queryClient]);

  const { mutate: completeTask, isPending: isCompleting } =
    useSchedulerTasksComplete({
      mutation: {
        onSuccess: invalidateTasks,
      },
    });

  const { mutate: reopenTask, isPending: isReopening } =
    useSchedulerTasksReopen({
      mutation: {
        onSuccess: invalidateTasks,
      },
    });

  const { mutate: deleteTaskMutate, isPending: isDeletingTask } =
    useSchedulerTasksDelete();

  const { mutate: deleteEventMutate, isPending: isDeletingEvent } =
    useSchedulerEventsDelete();

  const toggleTaskCompletion = useCallback(
    (uuid: string, currentStatus: boolean) => {
      if (currentStatus) {
        reopenTask({ uuid });
      } else {
        completeTask({ uuid });
      }
    },
    [completeTask, reopenTask],
  );

  const handleConfirmDeleteTask = useCallback(() => {
    if (!deletingTask) return;
    deleteTaskMutate(
      { uuid: deletingTask.uuid },
      createMutationCallbacks({
        successMsg: "Tarefa excluída com sucesso!",
        fallbackErrorMsg: "Erro ao excluir tarefa.",
        onSuccess: () => {
          setDeletingTask(null);
          invalidateTasks();
        },
      }),
    );
  }, [deletingTask, deleteTaskMutate, invalidateTasks]);

  const handleConfirmDeleteEvent = useCallback(() => {
    if (!deletingEvent) return;
    deleteEventMutate(
      { uuid: deletingEvent.uuid },
      createMutationCallbacks({
        successMsg: "Evento excluído com sucesso!",
        fallbackErrorMsg: "Erro ao excluir evento.",
        onSuccess: () => {
          setDeletingEvent(null);
          setSelectedEvent(null);
          invalidateEvents();
        },
      }),
    );
  }, [deletingEvent, deleteEventMutate, invalidateEvents]);

  const handleEventCreated = useCallback(() => {
    setCreateEventOpen(false);
    invalidateEvents();
  }, [invalidateEvents]);

  const handleEventUpdated = useCallback(() => {
    setSelectedEvent(null);
    invalidateEvents();
  }, [invalidateEvents]);

  return {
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
    setTaskFilter: handleTaskFilterChange,
    eventTypeFilter,
    setEventTypeFilter: handleEventTypeFilterChange,
    highlightedTaskId,
    isUpdatingTask: isCompleting || isReopening,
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
  };
}
