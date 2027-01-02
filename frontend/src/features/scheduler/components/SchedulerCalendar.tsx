import { memo, useCallback, useMemo, useState } from "react";
import { Calendar, dateFnsLocalizer, type SlotInfo, type View, Views } from "react-big-calendar";
import "react-big-calendar/lib/css/react-big-calendar.css";
import "./SchedulerCalendar.css";
import { format, getDay, startOfWeek } from "date-fns";
import { ptBR } from "date-fns/locale";

import type { EventOut } from "@/api/generated/v1/models/eventOut";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Badge } from "@/components/ui/badge";
import { EVENT_LABELS, EVENT_COLORS } from "../constants";

const locales = { "pt-BR": ptBR };

const localizer = dateFnsLocalizer({
  format,
  startOfWeek: (date: Date) => startOfWeek(date, { locale: ptBR }),
  getDay,
  locales,
});

interface CalendarEvent {
  title: string;
  start: Date;
  end: Date;
  allDay: boolean;
  resource: EventOut;
}

interface EventRendererProps {
  event: CalendarEvent;
}

const EventRenderer = memo(function EventRenderer({
  event,
}: EventRendererProps) {
  const isPayment = event.resource.event_type === "pagamento";

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div className="truncate px-1">{event.title}</div>
      </TooltipTrigger>
      <TooltipContent>
        <div className="space-y-1 text-xs">
          <p className="font-medium">{event.resource.title}</p>
          <p>
            Tipo:{" "}
            {EVENT_LABELS[event.resource.event_type] ??
              event.resource.event_type}
          </p>
          <p>Início: {format(event.start, "dd/MM/yyyy HH:mm")}</p>
          {event.resource.end_time ? (
            <p>Fim: {format(event.end, "dd/MM/yyyy HH:mm")}</p>
          ) : null}
          {event.resource.location ? (
            <p>Local: {event.resource.location}</p>
          ) : null}
          {isPayment ? (
            <p className="italic text-success-subtle-foreground">
              Evento gerado automaticamente (somente leitura)
            </p>
          ) : null}
        </div>
      </TooltipContent>
    </Tooltip>
  );
});

interface SchedulerCalendarProps {
  events: EventOut[];
  onSelectEvent: (event: EventOut) => void;
  onSelectSlot: (startTime: Date) => void;
}

const CALENDAR_COMPONENTS = {
  event: EventRenderer,
};

export const SchedulerCalendar = memo(function SchedulerCalendar({
  events,
  onSelectEvent,
  onSelectSlot,
}: SchedulerCalendarProps) {
  const [view, setView] = useState<View>(Views.MONTH);
  const [date, setDate] = useState<Date>(() => new Date());

  const calendarEvents = useMemo<CalendarEvent[]>(
    () =>
      events.map((event) => {
        const start = new Date(event.start_time);
        const end = event.end_time
          ? new Date(event.end_time)
          : new Date(start.getTime() + 60 * 60 * 1000);
        const weddingLabel = event.wedding_name ?? "Casamento";

        return {
          title: `${event.title} (${weddingLabel})`,
          start,
          end,
          allDay: false,
          resource: event,
        };
      }),
    [events],
  );

  const eventPropGetter = useCallback((event: CalendarEvent) => {
    const color = EVENT_COLORS[event.resource.event_type] ?? EVENT_COLORS.outro;
    const isPayment = event.resource.event_type === "pagamento";

    return {
      style: {
        backgroundColor: color,
        color: "#FFFFFF",
        borderLeft: `3px solid ${color}`,
        borderRadius: "calc(var(--radius) - 2px)",
        opacity: isPayment ? 0.9 : 1,
        cursor: "pointer",
      },
    };
  }, []);

  const handleSelectEvent = useCallback(
    (event: CalendarEvent) => {
      onSelectEvent(event.resource);
    },
    [onSelectEvent],
  );

  const handleSelectSlot = useCallback(
    (slotInfo: SlotInfo) => {
      onSelectSlot(slotInfo.start);
    },
    [onSelectSlot],
  );

  const handleNavigate = useCallback((newDate: Date) => {
    setDate(newDate);
  }, []);

  const handleViewChange = useCallback((newView: View) => {
    setView(newView);
  }, []);

  const messages = useMemo(
    () => ({
      allDay: "Dia inteiro",
      previous: "Anterior",
      next: "Próximo",
      today: "Hoje",
      month: "Mês",
      week: "Semana",
      day: "Dia",
      agenda: "Agenda",
      date: "Data",
      time: "Hora",
      event: "Evento",
      noEventsInRange: "Nenhum evento neste período.",
      showMore: (total: number) => `+${total} mais`,
    }),
    [],
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {Object.entries(EVENT_LABELS).map(([type, label]) => (
          <Badge
            key={type}
            variant="outline"
            className="gap-1.5 font-normal"
          >
            <span
              className="inline-block size-2.5 rounded-full shrink-0"
              style={{ backgroundColor: EVENT_COLORS[type] }}
              aria-hidden="true"
            />
            {type === "pagamento" ? `${label} (somente leitura)` : label}
          </Badge>
        ))}
      </div>

      <TooltipProvider>
        <Calendar
          localizer={localizer}
          events={calendarEvents}
          startAccessor="start"
          endAccessor="end"
          className="min-h-[650px]"
          views={[Views.MONTH, Views.WEEK, Views.AGENDA]}
          view={view}
          date={date}
          onView={handleViewChange}
          onNavigate={handleNavigate}
          onSelectEvent={handleSelectEvent}
          onSelectSlot={handleSelectSlot}
          selectable
          eventPropGetter={eventPropGetter}
          messages={messages}
          components={CALENDAR_COMPONENTS}
        />
      </TooltipProvider>
    </div>
  );
});
