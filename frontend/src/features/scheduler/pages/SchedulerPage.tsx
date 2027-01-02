import { useMemo } from "react";
import {
  Bell,
  CalendarClock,
  CalendarDays,
  CalendarIcon,
  Plus,
  TableIcon,
} from "lucide-react";

import { getApiErrorInfo } from "@/api/error-utils";
import { DataPagination } from "@/components/data-pagination";
import {
  EmptySectionState,
  PageContainer,
  PageFilterBar,
  PageHeader,
  SectionCard,
  TabSummaryBar,
  type TabSummaryItem,
} from "@/components/layouts";
import {
  ListPageErrorState,
  ListPageLoadingState,
} from "@/components/page-states";
import { Button } from "@/components/ui/button";
import { ConfirmDeleteDialog } from "@/components/ui/confirm-delete-dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { EVENT_LABELS } from "../constants";
import {
  useSchedulerPage,
  type SchedulerEventTypeFilter,
} from "../hooks/useSchedulerPage";
import { SchedulerEventsTable } from "../components/SchedulerEventsTable";
import { SchedulerCalendar } from "../components/SchedulerCalendar";
import { CreateEventDialog } from "../components/events/CreateEventDialog";
import { EditEventDialog } from "../components/events/EditEventDialog";

const EVENT_TYPE_FILTER_OPTIONS = [
  { value: "all", label: "Todos os tipos" },
  ...Object.entries(EVENT_LABELS).map(([value, label]) => ({ value, label })),
];

export default function SchedulerPage() {
  const {
    viewMode,
    setViewMode,
    weddingFilter,
    setWeddingFilter,
    eventTypeFilter,
    setEventTypeFilter,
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
  } = useSchedulerPage();

  const summaryItems: TabSummaryItem[] = useMemo(
    () => [
      {
        id: "total",
        label: "Eventos",
        value: summary.total,
        icon: CalendarDays,
      },
      {
        id: "upcoming",
        label: "Próximos 7 dias",
        value: summary.upcoming,
        icon: CalendarClock,
      },
      {
        id: "with-reminder",
        label: "Com lembrete",
        value: summary.withReminder,
        icon: Bell,
      },
    ],
    [summary],
  );

  const hasFilters = weddingFilter !== "all" || eventTypeFilter !== "all";
  const errorMessage = firstError
    ? getApiErrorInfo(
        firstError,
        "Não foi possível carregar o cronograma geral.",
      ).message
    : null;

  return (
    <PageContainer>
      <PageHeader
        title="Cronograma Geral"
        description="Compromissos de todos os casamentos em uma visão consolidada."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Modo de visualização"
              className="flex items-center gap-0.5 rounded-lg border border-border bg-muted p-0.5"
            >
              <Button
                type="button"
                variant="ghost"
                size="sm"
                aria-pressed={viewMode === "table"}
                onClick={() => setViewMode("table")}
                className={
                  viewMode === "table"
                    ? "gap-1.5 bg-card text-foreground shadow-sm hover:bg-card"
                    : "gap-1.5 text-muted-foreground hover:text-foreground"
                }
              >
                <TableIcon className="size-4" aria-hidden="true" />
                Tabela
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                aria-pressed={viewMode === "calendar"}
                onClick={() => setViewMode("calendar")}
                className={
                  viewMode === "calendar"
                    ? "gap-1.5 bg-card text-foreground shadow-sm hover:bg-card"
                    : "gap-1.5 text-muted-foreground hover:text-foreground"
                }
              >
                <CalendarIcon className="size-4" aria-hidden="true" />
                Calendário
              </Button>
            </div>

            <Button
              type="button"
              size="sm"
              onClick={handleCreateFromButton}
              className="gap-1.5"
            >
              <Plus className="size-4" aria-hidden="true" />
              Novo Evento
            </Button>
          </div>
        }
      />

      <TabSummaryBar items={summaryItems} />

      <PageFilterBar>
        <Select value={weddingFilter} onValueChange={setWeddingFilter}>
          <SelectTrigger
            className="w-full sm:w-56"
            aria-label="Filtrar por casamento"
          >
            <SelectValue placeholder="Todos os casamentos" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos os casamentos</SelectItem>
            {weddingOptions.map((option) => (
              <SelectItem key={option.uuid} value={option.uuid}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={eventTypeFilter}
          onValueChange={(value) =>
            setEventTypeFilter(value as SchedulerEventTypeFilter)
          }
        >
          <SelectTrigger
            className="w-full sm:w-48"
            aria-label="Filtrar por tipo de evento"
          >
            <SelectValue placeholder="Todos os tipos" />
          </SelectTrigger>
          <SelectContent>
            {EVENT_TYPE_FILTER_OPTIONS.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </PageFilterBar>

      {errorMessage ? (
        <ListPageErrorState message={errorMessage} onRetry={refetchAll} />
      ) : (
        <SectionCard
          icon={viewMode === "table" ? CalendarDays : CalendarIcon}
          title={
            viewMode === "table" ? "Próximos compromissos" : "Calendário"
          }
          count={viewMode === "table" ? eventsCount : calendarEvents.length}
          footer={
            viewMode === "table" && eventsCount > 0 ? (
              <DataPagination
                compact
                from={paginationInfo.from}
                to={paginationInfo.to}
                totalCount={eventsCount}
                totalPages={paginationInfo.totalPages}
                currentPage={paginationInfo.page}
                hasPrevious={paginationInfo.hasPrevious}
                hasNext={paginationInfo.hasNext}
                isFetching={isFetchingEvents}
                onPrevious={pagination.previousPage}
                onNext={pagination.nextPage}
                onGoToPage={pagination.goToPage}
              />
            ) : null
          }
        >
          {isLoading ? (
            <ListPageLoadingState withHeader={false} />
          ) : viewMode === "table" ? (
            events.length === 0 ? (
              <EmptySectionState
                icon={CalendarDays}
                title={
                  hasFilters
                    ? "Nenhum evento encontrado"
                    : "Nenhum evento cadastrado"
                }
                description={
                  hasFilters
                    ? "Tente ajustar os filtros de casamento ou tipo."
                    : "Agende reuniões, visitas técnicas e degustações para acompanhar a agenda da assessoria."
                }
                action={
                  !hasFilters ? (
                    <Button
                      type="button"
                      size="sm"
                      onClick={handleCreateFromButton}
                      className="gap-1.5"
                    >
                      <Plus className="size-4" aria-hidden="true" />
                      Novo Evento
                    </Button>
                  ) : undefined
                }
              />
            ) : (
              <SchedulerEventsTable
                events={events}
                onSelectEvent={handleSelectEvent}
                onDeleteEvent={handleRequestDelete}
              />
            )
          ) : (
            <SchedulerCalendar
              events={calendarEvents}
              onSelectEvent={handleSelectEvent}
              onSelectSlot={handleSelectSlot}
            />
          )}
        </SectionCard>
      )}

      {defaultWeddingUuid ? (
        <CreateEventDialog
          key={`${defaultWeddingUuid}-${createDefaultStart?.getTime() ?? "no-date"}`}
          weddingUuid={defaultWeddingUuid}
          open={createDialogOpen}
          onOpenChange={setCreateDialogOpen}
          onSuccess={handleCreateSuccess}
          defaultStartTime={createDefaultStart}
          weddingOptions={weddingOptions}
        />
      ) : null}

      {selectedEvent ? (
        <EditEventDialog
          event={selectedEvent}
          open={editDialogOpen}
          onOpenChange={setEditDialogOpen}
          onSuccess={handleEditSuccess}
          onDelete={handleRequestDelete}
        />
      ) : null}

      <ConfirmDeleteDialog
        open={Boolean(deletingEvent)}
        onOpenChange={(open) => {
          if (!open) setDeletingEvent(null);
        }}
        title="Excluir Evento"
        description="Esta ação removerá o evento do cronograma permanentemente."
        itemName={deletingEvent?.title ?? ""}
        onConfirm={handleConfirmDelete}
        isPending={isDeleting}
      />
    </PageContainer>
  );
}
