import { memo } from "react";
import { Bell, BellOff, Eye, Pencil, Trash2 } from "lucide-react";

import type { EventOut } from "@/api/generated/v1/models/eventOut";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateTimeBR } from "@/lib/formatters";
import { EVENT_COLORS, EVENT_LABELS } from "../constants";
import { formatReminderDuration } from "../utils/scheduler-helpers";

interface SchedulerEventsTableProps {
  events: EventOut[];
  onSelectEvent?: (event: EventOut) => void;
  onDeleteEvent?: (event: EventOut) => void;
}

/**
 * Tabela de apresentação (Dumb) dos compromissos do Cronograma Geral (ADR-024).
 */
export const SchedulerEventsTable = memo(function SchedulerEventsTable({
  events,
  onSelectEvent,
  onDeleteEvent,
}: SchedulerEventsTableProps) {
  const hasActions = Boolean(onSelectEvent || onDeleteEvent);

  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40 hover:bg-muted/40">
            <TableHead>Título</TableHead>
            <TableHead>Casamento</TableHead>
            <TableHead>Tipo</TableHead>
            <TableHead>Início</TableHead>
            <TableHead>Fim</TableHead>
            <TableHead>Lembrete</TableHead>
            {hasActions ? <TableHead className="text-right">Ações</TableHead> : null}
          </TableRow>
        </TableHeader>
        <TableBody>
          {events.map((event) => {
            const isPayment = event.event_type === "pagamento";
            const dotColor = EVENT_COLORS[event.event_type] ?? EVENT_COLORS.outro;

            return (
              <TableRow
                key={event.uuid}
                tabIndex={onSelectEvent ? 0 : undefined}
                className={
                  onSelectEvent
                    ? "cursor-pointer transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                    : undefined
                }
                onClick={() => onSelectEvent?.(event)}
                onKeyDown={(e) => {
                  if (
                    onSelectEvent &&
                    e.target === e.currentTarget &&
                    (e.key === "Enter" || e.key === " ")
                  ) {
                    e.preventDefault();
                    onSelectEvent(event);
                  }
                }}
              >
                <TableCell className="font-medium text-foreground">
                  {event.title}
                </TableCell>
                <TableCell className="text-muted-foreground">
                  {event.wedding_name ?? "Casamento vinculado"}
                </TableCell>
                <TableCell className="whitespace-nowrap">
                  <Badge variant="outline" className="gap-1.5 font-normal">
                    <span
                      className="size-2 rounded-full shrink-0"
                      style={{ backgroundColor: dotColor }}
                      aria-hidden="true"
                    />
                    {EVENT_LABELS[event.event_type] ?? event.event_type}
                  </Badge>
                </TableCell>
                <TableCell className="font-mono tabular-nums text-xs whitespace-nowrap">
                  {formatDateTimeBR(event.start_time)}
                </TableCell>
                <TableCell className="font-mono tabular-nums text-xs whitespace-nowrap text-muted-foreground">
                  {event.end_time ? formatDateTimeBR(event.end_time) : "—"}
                </TableCell>
                <TableCell className="whitespace-nowrap">
                  {event.reminder_enabled ? (
                    <span className="inline-flex items-center gap-1.5 text-xs text-foreground">
                      <Bell className="size-3.5 text-muted-foreground" aria-hidden="true" />
                      {formatReminderDuration(event.reminder_minutes_before ?? 0)}
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                      <BellOff className="size-3.5" aria-hidden="true" />
                      Sem lembrete
                    </span>
                  )}
                </TableCell>
                {hasActions ? (
                  <TableCell
                    className="text-right whitespace-nowrap"
                    onClick={(e) => e.stopPropagation()}
                    onKeyDown={(e) => e.stopPropagation()}
                  >
                    <div className="inline-flex items-center justify-end gap-1">
                      {onSelectEvent ? (
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="size-8 text-muted-foreground hover:text-foreground"
                          title={isPayment ? "Ver detalhes" : "Editar evento"}
                          aria-label={
                            isPayment
                              ? `Ver detalhes de ${event.title}`
                              : `Editar ${event.title}`
                          }
                          onClick={() => onSelectEvent(event)}
                        >
                          {isPayment ? (
                            <Eye className="size-4" aria-hidden="true" />
                          ) : (
                            <Pencil className="size-4" aria-hidden="true" />
                          )}
                        </Button>
                      ) : null}
                      {onDeleteEvent && !isPayment ? (
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="size-8 text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                          title="Excluir evento"
                          aria-label={`Excluir ${event.title}`}
                          onClick={() => onDeleteEvent(event)}
                        >
                          <Trash2 className="size-4" aria-hidden="true" />
                        </Button>
                      ) : null}
                    </div>
                  </TableCell>
                ) : null}
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
});
