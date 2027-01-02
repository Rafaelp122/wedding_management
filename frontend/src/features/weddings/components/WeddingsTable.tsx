import { memo } from "react";
import {
  getWeddingStatusBadgeStyle,
  getWeddingStatusLabel,
} from "@/features/weddings/utils/wedding-status";
import type { WeddingOut } from "@/api/generated/v1/models/weddingOut";
import { WeddingStatusEnum } from "@/api/generated/v1/models/weddingStatusEnum";

import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateBR, formatCurrencyBRCompact } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { Calendar, Pencil, Trash2, Check, AlertTriangle } from "lucide-react";

interface WeddingsTableProps {
  weddings: WeddingOut[];
  onWeddingClick: (wedding: WeddingOut) => void;
  onEditClick: (wedding: WeddingOut) => void;
  onDeleteClick: (wedding: WeddingOut) => void;
}

/**
 * Tabela de apresentação (Dumb) para a listagem de casamentos (ADR-024).
 */
export const WeddingsTable = memo(function WeddingsTable({
  weddings,
  onWeddingClick,
  onEditClick,
  onDeleteClick,
}: WeddingsTableProps) {
  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow className="border-b bg-muted/40 hover:bg-muted/40">
            <TableHead className="py-3.5 px-6 text-xs font-semibold text-muted-foreground uppercase tracking-wider h-auto">
              Noivos
            </TableHead>
            <TableHead className="py-3.5 px-6 text-xs font-semibold text-muted-foreground uppercase tracking-wider h-auto">
              Data do Evento
            </TableHead>
            <TableHead className="py-3.5 px-6 text-xs font-semibold text-muted-foreground uppercase tracking-wider h-auto">
              Status
            </TableHead>
            <TableHead className="py-3.5 px-6 text-xs font-semibold text-muted-foreground uppercase tracking-wider h-auto text-right">
              Convidados
            </TableHead>
            <TableHead className="py-3.5 px-6 text-xs font-semibold text-muted-foreground uppercase tracking-wider h-auto text-right">
              Orçamento
            </TableHead>
            <TableHead className="py-3.5 px-6 text-xs font-semibold text-muted-foreground uppercase tracking-wider h-auto text-right">
              Pendências
            </TableHead>
            <TableHead className="py-3.5 px-6 text-xs font-semibold text-muted-foreground uppercase tracking-wider h-auto text-right">
              Ações
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {weddings.map((wedding) => {
            const badgeStyle = getWeddingStatusBadgeStyle(wedding.status);
            const isCompleted = wedding.status === WeddingStatusEnum.COMPLETED;
            const pending =
              (wedding.overdue_installments ?? 0) +
              (wedding.incomplete_tasks ?? 0);

            return (
              <TableRow
                key={wedding.uuid}
                tabIndex={0}
                className="cursor-pointer transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                onClick={() => onWeddingClick(wedding)}
                onKeyDown={(e) => {
                  if (
                    e.target === e.currentTarget &&
                    (e.key === "Enter" || e.key === " ")
                  ) {
                    e.preventDefault();
                    onWeddingClick(wedding);
                  }
                }}
              >
                <TableCell className="py-3.5 px-6">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-foreground truncate">
                      {wedding.groom_name} &amp; {wedding.bride_name}
                    </p>
                    <p className="text-xs text-muted-foreground truncate">
                      {wedding.location}
                    </p>
                  </div>
                </TableCell>
                <TableCell className="py-3.5 px-6 whitespace-nowrap">
                  <div
                    className={cn(
                      "flex items-center text-sm",
                      isCompleted ? "text-muted-foreground" : "text-foreground",
                    )}
                  >
                    <Calendar
                      className="size-4 mr-2 text-muted-foreground shrink-0"
                      aria-hidden="true"
                    />
                    {formatDateBR(wedding.date, {
                      day: "2-digit",
                      month: "short",
                      year: "numeric",
                    })}
                  </div>
                </TableCell>
                <TableCell className="py-3.5 px-6 whitespace-nowrap">
                  <span
                    className={cn(
                      "inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium border",
                      badgeStyle.className,
                    )}
                  >
                    {badgeStyle.icon === "check" ? (
                      <Check className="size-3 mr-1" aria-hidden="true" />
                    ) : (
                      <span
                        className={cn(
                          "size-1.5 rounded-full mr-1.5",
                          badgeStyle.dotClassName,
                        )}
                        aria-hidden="true"
                      />
                    )}
                    {getWeddingStatusLabel(wedding.status)}
                  </span>
                </TableCell>
                <TableCell className="py-3.5 px-6 text-right font-mono tabular-nums text-sm">
                  {wedding.expected_guests ?? (
                    <span className="text-muted-foreground">—</span>
                  )}
                </TableCell>
                <TableCell className="py-3.5 px-6 text-right whitespace-nowrap">
                  {wedding.total_budget != null ? (
                    <span className="font-mono tabular-nums text-sm font-medium text-foreground">
                      {formatCurrencyBRCompact(wedding.total_budget)}
                    </span>
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )}
                </TableCell>
                <TableCell className="py-3.5 px-6 text-right whitespace-nowrap">
                  {pending === 0 ? (
                    <span className="text-sm text-muted-foreground">—</span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-sm font-medium font-mono tabular-nums text-warning-subtle-foreground">
                      <AlertTriangle className="size-3.5" aria-hidden="true" />
                      {pending}
                    </span>
                  )}
                </TableCell>
                <TableCell
                  className="py-3.5 px-6 text-right whitespace-nowrap"
                  onClick={(e) => e.stopPropagation()}
                  onKeyDown={(e) => e.stopPropagation()}
                >
                  {isCompleted ? (
                    <span className="text-xs text-muted-foreground">—</span>
                  ) : (
                    <div className="flex items-center justify-end gap-1">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="size-8 text-muted-foreground hover:text-foreground"
                        title="Editar"
                        aria-label={`Editar ${wedding.groom_name} & ${wedding.bride_name}`}
                        onClick={() => onEditClick(wedding)}
                      >
                        <Pencil className="size-4" aria-hidden="true" />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="size-8 text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                        title="Excluir"
                        aria-label={`Excluir ${wedding.groom_name} & ${wedding.bride_name}`}
                        onClick={() => onDeleteClick(wedding)}
                      >
                        <Trash2 className="size-4" aria-hidden="true" />
                      </Button>
                    </div>
                  )}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
});
