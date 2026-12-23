import { memo } from "react";
import {
  Bell,
  Lock,
  MapPin,
  MoreHorizontal,
  Pencil,
  Repeat,
  Trash2,
} from "lucide-react";

import type { EventOut } from "@/api/generated/v1/models/eventOut";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import {
  EVENT_BADGE_CLASSES,
  EVENT_DOT_CLASSES,
  formatEventRange,
  getEventTypeLabel,
  getRecurrenceLabel,
} from "../../utils/planning-helpers";

export interface TimelineEventCardProps {
  event: EventOut;
  onSelect: (event: EventOut) => void;
  onDelete: (event: EventOut) => void;
}

/**
 * Item de linha do tempo vertical do cronograma (Dumb, mobile-friendly).
 * Eventos de pagamento exibem proteção visual read-only (BR-S01).
 */
export const TimelineEventCard = memo(function TimelineEventCard({
  event,
  onSelect,
  onDelete,
}: TimelineEventCardProps) {
  const normalizedType = (event.event_type ?? "").toLowerCase();
  const isPayment = normalizedType === "pagamento";
  const hasRecurrence =
    Boolean(event.recurrence_rule) && event.recurrence_rule !== "none";

  return (
    <div className="relative pl-5 pb-4 last:pb-0 min-w-0">
      <span
        aria-hidden="true"
        className={cn(
          "absolute -left-[5px] top-4 size-2.5 rounded-full ring-4 ring-card",
          EVENT_DOT_CLASSES[normalizedType] ?? EVENT_DOT_CLASSES.outro,
        )}
      />

      <div
        className={cn(
          "flex items-start justify-between gap-2 rounded-lg border bg-background p-3 transition-colors min-w-0",
          isPayment
            ? "border-emerald-200/80 bg-emerald-50/30 dark:border-emerald-900/60 dark:bg-emerald-950/20"
            : "hover:border-primary/40 hover:bg-secondary/30",
        )}
      >
        <button
          type="button"
          onClick={() => onSelect(event)}
          className="flex-1 min-w-0 text-left space-y-1.5 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
        >
          <div className="flex flex-wrap items-center gap-1.5 text-xs font-mono text-muted-foreground">
            <span>{formatEventRange(event.start_time, event.end_time)}</span>
            {isPayment ? (
              <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400 font-sans font-medium">
                <Lock className="size-3" aria-hidden="true" />
                Somente leitura
              </span>
            ) : null}
          </div>

          <p className="text-sm font-medium text-foreground leading-snug break-words">
            {event.title}
          </p>

          <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
            <Badge
              variant="outline"
              className={cn(
                "text-[11px] font-medium px-2 py-0 rounded-full",
                EVENT_BADGE_CLASSES[normalizedType] ?? EVENT_BADGE_CLASSES.outro,
              )}
            >
              {getEventTypeLabel(event.event_type)}
            </Badge>

            {event.location ? (
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground min-w-0 max-w-full">
                <MapPin className="size-3 shrink-0" aria-hidden="true" />
                <span className="truncate">{event.location}</span>
              </span>
            ) : null}

            {hasRecurrence ? (
              <span
                className="inline-flex items-center gap-1 text-xs text-muted-foreground"
                title={`Recorrência: ${getRecurrenceLabel(event.recurrence_rule)}`}
              >
                <Repeat className="size-3 shrink-0" aria-hidden="true" />
                <span>{getRecurrenceLabel(event.recurrence_rule)}</span>
              </span>
            ) : null}

            {event.reminder_enabled ? (
              <span
                className="inline-flex items-center gap-1 text-xs text-muted-foreground"
                title="Lembrete diário ativo"
              >
                <Bell className="size-3 shrink-0" aria-hidden="true" />
                <span className="sr-only">Lembrete ativo</span>
              </span>
            ) : null}
          </div>
        </button>

        {isPayment ? (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={() => onSelect(event)}
            className="size-8 shrink-0 text-emerald-700 dark:text-emerald-400 cursor-pointer"
            aria-label={`Ver detalhes de ${event.title}`}
          >
            <Lock className="size-4" />
          </Button>
        ) : (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="size-8 -mt-0.5 -mr-1 shrink-0 text-muted-foreground hover:text-foreground cursor-pointer"
                aria-label={`Ações para ${event.title}`}
              >
                <MoreHorizontal className="size-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem
                onClick={() => onSelect(event)}
                className="cursor-pointer"
              >
                <Pencil className="mr-2 size-4" />
                Editar
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={() => onDelete(event)}
                className="text-destructive focus:text-destructive cursor-pointer"
              >
                <Trash2 className="mr-2 size-4" />
                Excluir
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        )}
      </div>
    </div>
  );
});
