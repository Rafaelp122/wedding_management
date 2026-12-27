import { memo } from "react";
import { AlertTriangle, Calendar, Receipt } from "lucide-react";
import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DropdownMenuItem } from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { TableRowActionsMenu } from "@/components/table-row-actions-menu";
import { EmptySectionState } from "@/components/layouts";
import { formatCurrencyBR, formatDateBR } from "@/lib/formatters";
import { statusLabel, statusVariant } from "./constants";

interface WeddingExpensesTableProps {
  expenses: ExpenseOut[];
  onEditExpense: (expense: ExpenseOut) => void;
  onDeleteExpense: (expense: ExpenseOut) => void;
  onDetailExpense: (expense: ExpenseOut) => void;
  emptyAction?: React.ReactNode;
}

export const WeddingExpensesTable = memo(function WeddingExpensesTable({
  expenses,
  onEditExpense,
  onDeleteExpense,
  onDetailExpense,
  emptyAction,
}: WeddingExpensesTableProps) {
  if (expenses.length === 0) {
    return (
      <EmptySectionState
        icon={Receipt}
        title="Nenhuma despesa encontrada"
        description="Ajuste os filtros aplicados ou cadastre uma nova despesa para este casamento."
        action={emptyAction}
      />
    );
  }

  return (
    <>
      {/* Cards responsivos no mobile */}
      <div className="space-y-3 md:hidden">
        {expenses.map((expense) => {
          const status = expense.status ?? "PENDING";
          const paidCount = expense.paid_installments_count ?? 0;
          const totalCount = expense.installments_count ?? 0;
          const overdueCount = expense.overdue_installments_count ?? 0;
          const expenseName = expense.name || expense.description || "N/A";

          return (
            <div
              key={expense.uuid}
              className="rounded-lg border border-border bg-card p-3.5 space-y-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onDetailExpense(expense)}
                  className="text-left min-w-0 flex-1 cursor-pointer"
                >
                  <p className="text-sm font-semibold text-foreground truncate">
                    {expenseName}
                  </p>
                  <p className="text-xs text-muted-foreground truncate">
                    {expense.category_name || "Sem categoria"}
                  </p>
                </button>
                <div className="flex items-center gap-1 shrink-0">
                  <Badge
                    variant={statusVariant[status] ?? "outline"}
                    className="text-[10px] h-5"
                  >
                    {statusLabel[status] ?? status}
                  </Badge>
                  <TableRowActionsMenu label="Ações da despesa">
                    <DropdownMenuItem onClick={() => onDetailExpense(expense)}>
                      Detalhes
                    </DropdownMenuItem>
                    <DropdownMenuItem onClick={() => onEditExpense(expense)}>
                      Editar
                    </DropdownMenuItem>
                    <DropdownMenuItem
                      className="text-destructive"
                      onClick={() => onDeleteExpense(expense)}
                    >
                      Excluir
                    </DropdownMenuItem>
                  </TableRowActionsMenu>
                </div>
              </div>

              <div className="flex items-center justify-between text-xs pt-2 border-t border-border">
                <div className="space-y-0.5 text-muted-foreground">
                  <span className="block">
                    Parcelas: {paidCount}/{totalCount}
                  </span>
                  {expense.next_due_date ? (
                    <span className="flex items-center gap-1">
                      <Calendar className="size-3" aria-hidden="true" />
                      Próx.: {formatDateBR(expense.next_due_date)}
                    </span>
                  ) : null}
                  {overdueCount > 0 ? (
                    <span className="flex items-center gap-1 text-destructive font-medium">
                      <AlertTriangle className="size-3" aria-hidden="true" />
                      {overdueCount} em atraso
                    </span>
                  ) : null}
                </div>
                <span className="font-mono text-sm font-bold text-foreground tabular-nums">
                  R$ {formatCurrencyBR(Number(expense.actual_amount))}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Tabela completa no desktop */}
      <div className="hidden md:block rounded-md border overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Nome</TableHead>
              <TableHead>Categoria</TableHead>
              <TableHead className="text-right">Valor Est.</TableHead>
              <TableHead className="text-right">Valor Real.</TableHead>
              <TableHead>Parcelas</TableHead>
              <TableHead>Próx. Venc.</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="w-10" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {expenses.map((expense) => {
              const status = expense.status ?? "PENDING";
              const paidCount = expense.paid_installments_count ?? 0;
              const totalCount = expense.installments_count ?? 0;
              const overdueCount = expense.overdue_installments_count ?? 0;
              const expenseName = expense.name || expense.description || "N/A";

              return (
                <TableRow
                  key={expense.uuid}
                  className="hover:bg-muted/50"
                >
                  <TableCell className="font-medium text-sm max-w-52 truncate p-0">
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Button
                          variant="link"
                          className="h-auto w-full justify-start px-4 py-3 text-sm font-medium text-foreground hover:no-underline"
                          onClick={() => onDetailExpense(expense)}
                        >
                          <span className="truncate">{expenseName}</span>
                        </Button>
                      </TooltipTrigger>
                      <TooltipContent>{expenseName}</TooltipContent>
                    </Tooltip>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {expense.category_name || expense.category?.substring(0, 8) || "—"}
                  </TableCell>
                  <TableCell className="text-right text-xs tabular-nums">
                    R$ {formatCurrencyBR(Number(expense.estimated_amount))}
                  </TableCell>
                  <TableCell className="text-right font-medium text-sm tabular-nums">
                    R$ {formatCurrencyBR(Number(expense.actual_amount))}
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-1.5">
                      <span className="text-xs text-muted-foreground tabular-nums">
                        {paidCount}/{totalCount}
                      </span>
                      {overdueCount > 0 ? (
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <AlertTriangle
                              className="size-3.5 text-destructive"
                              aria-label={`${overdueCount} parcela(s) em atraso`}
                            />
                          </TooltipTrigger>
                          <TooltipContent>
                            {overdueCount} parcela(s) em atraso
                          </TooltipContent>
                        </Tooltip>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground tabular-nums">
                    {expense.next_due_date ? formatDateBR(expense.next_due_date) : "—"}
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant={statusVariant[status] ?? "outline"}
                      className="text-[10px] h-5"
                    >
                      {statusLabel[status] ?? status}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    <TableRowActionsMenu label="Ações da despesa">
                      <DropdownMenuItem onClick={() => onEditExpense(expense)}>
                        Editar
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        className="text-destructive"
                        onClick={() => onDeleteExpense(expense)}
                      >
                        Excluir
                      </DropdownMenuItem>
                    </TableRowActionsMenu>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
    </>
  );
});
