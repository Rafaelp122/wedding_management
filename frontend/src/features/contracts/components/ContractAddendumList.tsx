import { memo, useMemo, useState } from "react";
import { Plus, CheckCircle, Ban, Trash2, Paperclip } from "lucide-react";
import type { ContractAddendumOut } from "@/api/generated/v1/models/contractAddendumOut";
import { formatCurrencyBR, formatDateBR } from "@/lib/formatters";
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
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { STATUS_STYLES, STATUS_LABELS } from "@/features/contracts/constants";
import {
  ADDENDUM_FILTER_OPTIONS,
  countAddendumsByStatus,
  filterAddendumsByStatus,
  sumAddendumAmounts,
  type AddendumStatusFilter,
} from "../utils/addendum-helpers";

export interface ContractAddendumListProps {
  addendums: ContractAddendumOut[];
  onSignAddendum?: (addendum: ContractAddendumOut) => void;
  onCancelAddendum?: (addendum: ContractAddendumOut) => void;
  onDeleteAddendum?: (addendum: ContractAddendumOut) => void;
  onCreateAddendum?: () => void;
  isBusy?: boolean;
}

export const ContractAddendumList = memo(function ContractAddendumList({
  addendums,
  onSignAddendum,
  onCancelAddendum,
  onDeleteAddendum,
  onCreateAddendum,
  isBusy = false,
}: ContractAddendumListProps) {
  const [statusFilter, setStatusFilter] = useState<AddendumStatusFilter>("ALL");

  const counts = useMemo(() => countAddendumsByStatus(addendums), [addendums]);
  const visibleAddendums = useMemo(
    () => filterAddendumsByStatus(addendums, statusFilter),
    [addendums, statusFilter],
  );
  const visibleSubtotal = useMemo(
    () => sumAddendumAmounts(visibleAddendums),
    [visibleAddendums],
  );

  const hasActions = Boolean(
    onSignAddendum || onCancelAddendum || onDeleteAddendum,
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-semibold">Termos Aditivos</h4>
        {onCreateAddendum && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-7 text-xs"
            onClick={onCreateAddendum}
          >
            <Plus className="size-3 mr-1" />
            Criar Aditivo
          </Button>
        )}
      </div>

      {addendums.length === 0 ? (
        <div className="rounded-md border border-dashed p-4 text-center text-sm text-muted-foreground">
          Nenhum aditivo registrado para este contrato.
        </div>
      ) : (
        <>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filtrar aditivos por status">
            {ADDENDUM_FILTER_OPTIONS.map((opt) => {
              const isActive = statusFilter === opt.value;
              const count = counts[opt.value];
              return (
                <Button
                  key={opt.value}
                  type="button"
                  variant={isActive ? "default" : "outline"}
                  size="sm"
                  className="h-6 px-2 text-[11px]"
                  onClick={() => setStatusFilter(opt.value)}
                  aria-pressed={isActive}
                >
                  {opt.label} ({count})
                </Button>
              );
            })}
          </div>

          {visibleAddendums.length === 0 ? (
            <div className="rounded-md border border-dashed p-4 text-center text-sm text-muted-foreground">
              Nenhum aditivo com este status.
            </div>
          ) : (
            <div className="rounded-md border overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/50 hover:bg-muted/50">
                    <TableHead className="h-9 px-3 text-xs">Justificativa</TableHead>
                    <TableHead className="h-9 px-3 text-xs w-24">Data</TableHead>
                    <TableHead className="h-9 px-3 text-xs text-right w-28">Valor</TableHead>
                    <TableHead className="h-9 px-3 text-xs text-center w-24">Status</TableHead>
                    {hasActions && (
                      <TableHead className="h-9 px-3 text-xs text-center w-28">
                        Ações
                      </TableHead>
                    )}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {visibleAddendums.map((addendum) => (
                    <TableRow key={addendum.uuid}>
                      <TableCell className="px-3 py-2 max-w-[200px]">
                        <div className="flex items-center gap-1.5 min-w-0">
                          <Tooltip>
                            <TooltipTrigger asChild>
                              <span className="truncate block font-medium cursor-help text-sm">
                                {addendum.justification}
                              </span>
                            </TooltipTrigger>
                            <TooltipContent side="top" className="max-w-xs">
                              {addendum.justification}
                            </TooltipContent>
                          </Tooltip>
                          {addendum.has_file ? (
                            <Paperclip
                              className="size-3.5 text-muted-foreground shrink-0"
                              aria-label={addendum.file_name || "Documento anexado"}
                            />
                          ) : null}
                        </div>
                      </TableCell>
                      <TableCell className="px-3 py-2 text-xs text-muted-foreground whitespace-nowrap">
                        {addendum.signed_date
                          ? formatDateBR(addendum.signed_date)
                          : formatDateBR(addendum.created_at)}
                      </TableCell>
                      <TableCell className="px-3 py-2 text-right font-medium whitespace-nowrap text-sm">
                        R$ {formatCurrencyBR(Number(addendum.amount))}
                      </TableCell>
                      <TableCell className="px-3 py-2 text-center whitespace-nowrap">
                        <Badge
                          className={`text-[10px] h-5 ${STATUS_STYLES[addendum.status] || ""}`}
                        >
                          {STATUS_LABELS[addendum.status] || addendum.status}
                        </Badge>
                      </TableCell>
                      {hasActions && (
                        <TableCell className="px-3 py-2 text-center whitespace-nowrap">
                          {addendum.status === "PENDING" && (
                            <div className="inline-flex items-center gap-1">
                              {onSignAddendum && (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  className="h-7 px-2 text-xs text-emerald-700 hover:text-emerald-800 hover:bg-emerald-50 dark:text-emerald-400 dark:hover:bg-emerald-950"
                                  onClick={() => onSignAddendum(addendum)}
                                  disabled={isBusy}
                                  title="Assinar aditivo"
                                >
                                  <CheckCircle className="size-3.5 mr-1" />
                                  Assinar
                                </Button>
                              )}
                              {onCancelAddendum && (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  className="size-7 text-amber-700 hover:bg-amber-50 dark:text-amber-400 dark:hover:bg-amber-950"
                                  onClick={() => onCancelAddendum(addendum)}
                                  disabled={isBusy}
                                  aria-label="Cancelar aditivo"
                                  title="Cancelar aditivo"
                                >
                                  <Ban className="size-3.5" />
                                </Button>
                              )}
                              {onDeleteAddendum && (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  className="size-7 text-destructive hover:bg-destructive/10"
                                  onClick={() => onDeleteAddendum(addendum)}
                                  disabled={isBusy}
                                  aria-label="Excluir aditivo"
                                  title="Excluir aditivo"
                                >
                                  <Trash2 className="size-3.5" />
                                </Button>
                              )}
                            </div>
                          )}
                        </TableCell>
                      )}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}

          <p className="text-xs text-muted-foreground text-right">
            Subtotal exibido:{" "}
            <strong className="text-foreground" data-testid="addendum-subtotal">
              R$ {formatCurrencyBR(visibleSubtotal)}
            </strong>
          </p>
        </>
      )}
    </div>
  );
});
