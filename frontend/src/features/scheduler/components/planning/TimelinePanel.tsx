import { memo } from "react";
import { AlertCircle, CalendarClock, Plus } from "lucide-react";

import type { EventOut } from "@/api/generated/v1/models/eventOut";
import { DataPagination } from "@/components/data-pagination";
import { EmptySectionState, SectionCard } from "@/components/layouts";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import type { PaginationInfo } from "@/hooks/use-pagination";
import { EVENT_LABELS } from "../../constants";
import type { EventTypeFilter } from "../../utils/planning-helpers";
import { TimelineEventCard } from "./TimelineEventCard";

export interface TimelinePanelProps {
  events: EventOut[];
  eventsTotalCount: number;
  eventTypeFilter: EventTypeFilter;
  onEventTypeFilterChange: (value: EventTypeFilter) => void;
  paginationInfo: PaginationInfo;
  isFetching: boolean;
  onPreviousPage: () => void;
  onNextPage: () => void;
  onGoToPage: (page: number) => void;
  isLoading: boolean;
  error: unknown;
  onCreate: () => void;
  onSelect: (event: EventOut) => void;
  onDelete: (event: EventOut) => void;
}

const FILTER_OPTIONS = [
  { value: "all", label: "Todos os tipos" },
  ...Object.entries(EVENT_LABELS).map(([value, label]) => ({ value, label })),
];

/**
 * Painel apresentacional (Dumb) do Cronograma de Eventos na aba unificada.
 * Altura travada apenas no desktop (``lg:h-[580px]``), mantendo fluxo natural no mobile.
 */
export const TimelinePanel = memo(function TimelinePanel({
  events,
  eventsTotalCount,
  eventTypeFilter,
  onEventTypeFilterChange,
  paginationInfo,
  isFetching,
  onPreviousPage,
  onNextPage,
  onGoToPage,
  isLoading,
  error,
  onCreate,
  onSelect,
  onDelete,
}: TimelinePanelProps) {
  const hasAnyEvent = eventsTotalCount > 0 || events.length > 0;

  const headerAction = hasAnyEvent ? (
    <Select
      value={eventTypeFilter}
      onValueChange={onEventTypeFilterChange}
    >
      <SelectTrigger
        className="h-8 w-full sm:w-[155px] text-xs"
        aria-label="Filtrar eventos por tipo"
      >
        <SelectValue placeholder="Filtrar tipo" />
      </SelectTrigger>
      <SelectContent>
        {FILTER_OPTIONS.map((opt) => (
          <SelectItem key={opt.value} value={opt.value} className="text-xs">
            {opt.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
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
      id="planning-timeline-section"
      icon={CalendarClock}
      title="Cronograma"
      count={eventsTotalCount}
      description="Reuniões, visitas, degustações e vencimentos financeiros."
      headerAction={headerAction}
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
            Não foi possível carregar o cronograma deste casamento.
          </AlertDescription>
        </Alert>
      ) : !hasAnyEvent ? (
        <EmptySectionState
          icon={CalendarClock}
          title="Nenhum evento agendado"
          description="Registre reuniões, visitas técnicas ou marcos importantes."
          action={
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onCreate}
              className="gap-1.5 cursor-pointer"
            >
              <Plus className="size-4" />
              Novo Evento
            </Button>
          }
        />
      ) : events.length === 0 ? (
        <EmptySectionState
          variant="compact"
          title="Nenhum evento deste tipo"
          description="Escolha outro tipo para visualizar os compromissos."
          action={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onEventTypeFilterChange("all")}
              className="cursor-pointer"
            >
              Mostrar todos
            </Button>
          }
        />
      ) : (
        <div className="border-l-2 border-border ml-1.5">
          {events.map((event) => (
            <TimelineEventCard
              key={event.uuid}
              event={event}
              onSelect={onSelect}
              onDelete={onDelete}
            />
          ))}
        </div>
      )}
    </SectionCard>
  );
});
