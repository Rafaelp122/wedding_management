import { useCallback, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  useSchedulerEventsList,
  useSchedulerEventsDelete,
  getSchedulerEventsListQueryKey,
  useSchedulerSummaryGet,
  getSchedulerSummaryGetQueryKey,
} from "@/api/generated/v1/endpoints/scheduler/scheduler";
import { useWeddingsList } from "@/api/generated/v1/endpoints/weddings/weddings";
import type { EventOut } from "@/api/generated/v1/models/eventOut";
import type { SchedulerEventsListEventType } from "@/api/generated/v1/models/schedulerEventsListEventType";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";
import { mapSchedulerSummary } from "../utils/scheduler-helpers";

type ViewMode = "table" | "calendar";
export type SchedulerEventTypeFilter = "all" | NonNullable<SchedulerEventsListEventType>;

const WEDDINGS_PAGE_SIZE = 100;
const CALENDAR_EVENTS_LIMIT = 200;

/**
 * Hook principal para gerenciar o estado, dados e interações do Cronograma Geral.
 *
 * Mantém uma consulta paginada para a tabela e uma consulta ampla para o calendário,
 * além de filtros server-side por casamento e tipo e fluxo de exclusão com confirmação.
 */
export function useSchedulerPage() {
  const [viewMode, setViewMode] = useState<ViewMode>("table");
  const [weddingFilter, setWeddingFilter] = useState<string>("all");
  const [eventTypeFilter, setEventTypeFilter] =
    useState<SchedulerEventTypeFilter>("all");
  const queryClient = useQueryClient();

  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [createDefaultStart, setCreateDefaultStart] = useState<Date | undefined>();

  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [selectedEvent, setSelectedEvent] = useState<EventOut | null>(null);
  const [deletingEvent, setDeletingEvent] = useState<EventOut | null>(null);

  const pagination = usePagination(10);
  const { resetPage } = pagination;

  const filterParams = useMemo(
    () => ({
      ...(weddingFilter !== "all" ? { wedding_id: weddingFilter } : {}),
      ...(eventTypeFilter !== "all" ? { event_type: eventTypeFilter } : {}),
    }),
    [weddingFilter, eventTypeFilter],
  );

  const {
    data: eventsResponse,
    isLoading: isLoadingEvents,
    isFetching: isFetchingEvents,
    error: eventsError,
    refetch: refetchEvents,
  } = useSchedulerEventsList(
    {
      ...filterParams,
      limit: pagination.limit,
      offset: pagination.offset,
    },
    {
      query: {
        placeholderData: (previousData) => previousData,
      },
    },
  );

  const {
    data: calendarEventsResponse,
    isLoading: isLoadingCalendarEvents,
    error: calendarEventsError,
    refetch: refetchCalendarEvents,
  } = useSchedulerEventsList(
    {
      ...filterParams,
      limit: CALENDAR_EVENTS_LIMIT,
      offset: 0,
    },
    {
      query: {
        enabled: viewMode === "calendar",
        placeholderData: (previousData) => previousData,
      },
    },
  );

  const {
    data: summaryResponse,
    isLoading: isLoadingSummary,
    error: summaryError,
    refetch: refetchSummary,
  } = useSchedulerSummaryGet();

  const {
    data: weddingsResponse,
    isLoading: isLoadingWeddings,
    error: weddingsError,
    refetch: refetchWeddings,
  } = useWeddingsList({ limit: WEDDINGS_PAGE_SIZE });

  const { mutate: deleteEvent, isPending: isDeleting } =
    useSchedulerEventsDelete();

  const events = useMemo(() => eventsResponse?.data.items ?? [], [eventsResponse]);
  const eventsCount = eventsResponse?.data.count ?? 0;
  const calendarEvents = useMemo(
    () => calendarEventsResponse?.data.items ?? [],
    [calendarEventsResponse],
  );
  const weddings = useMemo(
    () => weddingsResponse?.data.items ?? [],
    [weddingsResponse],
  );

  const paginationInfo = getPaginationInfo(
    pagination.page,
    pagination.pageSize,
    eventsCount,
  );

  const isLoading =
    isLoadingEvents ||
    isLoadingWeddings ||
    isLoadingSummary ||
    (viewMode === "calendar" && isLoadingCalendarEvents);

  const firstError =
    eventsError ??
    (viewMode === "calendar" ? calendarEventsError : undefined) ??
    summaryError ??
    weddingsError;

  const summary = useMemo(
    () => mapSchedulerSummary(summaryResponse?.data),
    [summaryResponse],
  );

  const handleWeddingFilterChange = useCallback(
    (value: string) => {
      setWeddingFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleEventTypeFilterChange = useCallback(
    (value: SchedulerEventTypeFilter) => {
      setEventTypeFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const invalidateScheduler = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: getSchedulerEventsListQueryKey() });
    queryClient.invalidateQueries({ queryKey: getSchedulerSummaryGetQueryKey() });
  }, [queryClient]);

  const refetchAll = useCallback(() => {
    refetchEvents();
    refetchSummary();
    refetchWeddings();
    if (viewMode === "calendar") {
      refetchCalendarEvents();
    }
  }, [
    refetchEvents,
    refetchSummary,
    refetchWeddings,
    refetchCalendarEvents,
    viewMode,
  ]);

  const handleSelectEvent = useCallback((event: EventOut) => {
    setSelectedEvent(event);
    setEditDialogOpen(true);
  }, []);

  const handleEditSuccess = useCallback(() => {
    setEditDialogOpen(false);
    setSelectedEvent(null);
    invalidateScheduler();
  }, [invalidateScheduler]);

  const handleRequestDelete = useCallback((event: EventOut) => {
    setEditDialogOpen(false);
    setSelectedEvent(null);
    setDeletingEvent(event);
  }, []);

  const handleConfirmDelete = useCallback(() => {
    if (!deletingEvent) return;
    deleteEvent(
      { uuid: deletingEvent.uuid },
      createMutationCallbacks({
        successMsg: "Evento excluído com sucesso!",
        fallbackErrorMsg: "Erro ao excluir evento.",
        onSuccess: () => {
          setDeletingEvent(null);
          invalidateScheduler();
        },
      }),
    );
  }, [deleteEvent, deletingEvent, invalidateScheduler]);

  const weddingOptions = useMemo(
    () =>
      weddings.map((w) => ({
        uuid: w.uuid,
        label: `${w.bride_name} & ${w.groom_name}`,
      })),
    [weddings],
  );

  const defaultWeddingUuid =
    weddingFilter !== "all"
      ? weddingFilter
      : weddingOptions.length > 0
        ? weddingOptions[0].uuid
        : "";

  const handleSelectSlot = useCallback(
    (startTime: Date) => {
      if (weddingOptions.length === 0) {
        toast.warning("Crie um casamento antes de adicionar eventos.");
        return;
      }
      setCreateDefaultStart(startTime);
      setCreateDialogOpen(true);
    },
    [weddingOptions],
  );

  const handleCreateFromButton = useCallback(() => {
    if (weddingOptions.length === 0) {
      toast.warning("Crie um casamento antes de adicionar eventos.");
      return;
    }
    setCreateDefaultStart(undefined);
    setCreateDialogOpen(true);
  }, [weddingOptions]);

  const handleCreateSuccess = useCallback(() => {
    setCreateDialogOpen(false);
    setCreateDefaultStart(undefined);
    invalidateScheduler();
  }, [invalidateScheduler]);

  return {
    viewMode,
    setViewMode,
    weddingFilter,
    setWeddingFilter: handleWeddingFilterChange,
    eventTypeFilter,
    setEventTypeFilter: handleEventTypeFilterChange,
    createDialogOpen,
    setCreateDialogOpen,
    createDefaultStart,
    editDialogOpen,
    setEditDialogOpen,
    selectedEvent,
    deletingEvent,
    setDeletingEvent,
    isDeleting,
    pagination,
    events,
    eventsCount,
    calendarEvents,
    paginationInfo,
    isLoading,
    isFetchingEvents,
    firstError,
    refetchAll,
    summary,
    weddingOptions,
    defaultWeddingUuid,
    handleSelectEvent,
    handleEditSuccess,
    handleRequestDelete,
    handleConfirmDelete,
    handleSelectSlot,
    handleCreateFromButton,
    handleCreateSuccess,
  };
}
