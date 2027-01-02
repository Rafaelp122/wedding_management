import { memo } from "react";
import { CalendarClock, ChevronRight, MapPin } from "lucide-react";
import type { WeddingDashboardOut } from "@/api/generated/v1/models/weddingDashboardOut";
import { Badge } from "@/components/ui/badge";
import { formatDateTimeBR } from "@/lib/formatters";

type UpcomingEvent = NonNullable<WeddingDashboardOut["upcoming_events"]>[number];

const EVENT_TYPE_LABELS: Record<string, string> = {
  reuniao: "Reunião",
  visita: "Visita Técnica",
  degustacao: "Degustação",
  outro: "Outro",
};

interface UpcomingEventsListProps {
  events: UpcomingEvent[];
  onEventClick?: (eventUuid: string) => void;
}

/**
 * Componente de apresentação (Dumb) para exibir os próximos eventos operacionais
 * do cronograma na aba Visão Geral do casamento (ADR-024).
 */
export const UpcomingEventsList = memo(function UpcomingEventsList({
  events,
  onEventClick,
}: UpcomingEventsListProps) {
  if (events.length === 0) {
    return null;
  }

  return (
    <div className="space-y-2.5">
      {events.map((event) => {
        const typeLabel = EVENT_TYPE_LABELS[event.event_type] ?? event.event_type;
        const content = (
          <>
            <div className="p-2 rounded-md bg-primary/10 text-primary shrink-0">
              <CalendarClock className="size-4" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1 text-left space-y-0.5">
              <div className="flex items-center gap-2 flex-wrap">
                <p className="text-sm font-medium text-foreground truncate">
                  {event.title}
                </p>
                <Badge variant="secondary" className="text-[11px] font-medium shrink-0">
                  {typeLabel}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground font-mono">
                {formatDateTimeBR(event.start_time)}
              </p>
              {event.location ? (
                <p className="text-xs text-muted-foreground flex items-center gap-1 truncate">
                  <MapPin className="size-3 shrink-0" aria-hidden="true" />
                  <span className="truncate">{event.location}</span>
                </p>
              ) : null}
            </div>
            {onEventClick ? (
              <ChevronRight
                className="size-4 text-muted-foreground shrink-0 self-center"
                aria-hidden="true"
              />
            ) : null}
          </>
        );

        if (onEventClick) {
          return (
            <button
              key={event.uuid}
              type="button"
              onClick={() => onEventClick(event.uuid)}
              className="w-full flex items-start gap-3 p-3 rounded-lg border border-border bg-card hover:bg-muted/50 transition-colors cursor-pointer"
            >
              {content}
            </button>
          );
        }

        return (
          <div
            key={event.uuid}
            className="flex items-start gap-3 p-3 rounded-lg border border-border bg-card"
          >
            {content}
          </div>
        );
      })}
    </div>
  );
});
