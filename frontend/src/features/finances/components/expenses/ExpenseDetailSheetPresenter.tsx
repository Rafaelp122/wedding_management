import type { ReactNode } from "react";
import { RefreshCw } from "lucide-react";

import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
import type { InstallmentOut } from "@/api/generated/v1/models/installmentOut";
import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import { DELIVERY_STATUS_LABELS } from "@/features/logistics/constants";
import { formatCurrencyBR } from "@/lib/formatters";
import { calculateExpenseProgress } from "@/features/finances/utils/expenseCalculations";

import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

import { ExpenseInstallmentRow } from "./ExpenseInstallmentRow";
import { statusVariant, statusLabel } from "./constants";

export interface ExpenseDetailSheetPresenterProps {
  expense: ExpenseOut;
  installments: InstallmentOut[];
  linkedItems?: ItemOut[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  isLoadingInstallments: boolean;
  payingUuid: string | null;
  adjustingUuid?: string | null;
  onTogglePayment: (uuid: string, isPaid: boolean) => Promise<void> | void;
  onAdjustInstallment?: (
    uuid: string,
    payload: { amount?: string; due_date?: string },
  ) => Promise<void> | void;
  onToggleRedistribute: () => void;
  redistributeSlot?: ReactNode;
}

export function ExpenseDetailSheetPresenter({
  expense,
  installments,
  linkedItems = [],
  open,
  onOpenChange,
  isLoadingInstallments,
  payingUuid,
  adjustingUuid = null,
  onTogglePayment,
  onAdjustInstallment,
  onToggleRedistribute,
  redistributeSlot,
}: ExpenseDetailSheetPresenterProps) {
  const paidCount = expense.paid_installments_count ?? 0;
  const totalCount = expense.installments_count ?? 0;
  const totalPaid = Number(expense.total_paid ?? 0);
  const actualAmount = Number(expense.actual_amount ?? 0);
  const progress = calculateExpenseProgress(expense);

  const hasAnyPaid = paidCount > 0;

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="sm:max-w-[600px] h-full overflow-y-auto">
        <SheetHeader>
          <SheetTitle className="flex items-center justify-between pr-8">
            <span className="truncate">
              {expense.name || expense.description || "N/A"}
            </span>
            <Badge
              variant={
                statusVariant[expense.status ?? "PENDING"] ?? "outline"
              }
            >
              {statusLabel[expense.status ?? "PENDING"] ?? expense.status}
            </Badge>
          </SheetTitle>
          <SheetDescription asChild>
            <div className="space-y-1 pt-1">
              <p className="text-sm">
                Categoria:{" "}
                <span className="font-medium text-foreground">
                  {expense.category_name ||
                    expense.category.substring(0, 8)}
                </span>
              </p>
              {expense.contract_description ? (
                <p className="text-sm">
                  Contrato:{" "}
                  <span className="font-medium text-foreground">
                    {expense.contract_description}
                  </span>
                </p>
              ) : null}
              {expense.supplier_name ? (
                <p className="text-sm">
                  Fornecedor:{" "}
                  <span className="font-medium text-foreground">
                    {expense.supplier_name}
                  </span>
                </p>
              ) : null}
              {expense.description ? (
                <p className="text-sm text-muted-foreground pt-1">
                  {expense.description}
                </p>
              ) : null}
            </div>
          </SheetDescription>
        </SheetHeader>

        <div className="space-y-4 mt-4">
          <div className="rounded-lg border bg-muted/30 p-4 space-y-2">
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">
                {paidCount}/{totalCount} marcadas como pagas
              </span>
              <span className="font-medium tabular-nums">
                R$ {formatCurrencyBR(totalPaid)} de R$ {formatCurrencyBR(actualAmount)}
              </span>
            </div>
            <Progress value={progress} className="h-2" />
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <h4 className="text-sm font-semibold">Parcelas</h4>
              {!hasAnyPaid && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-7 text-xs gap-1"
                  onClick={onToggleRedistribute}
                >
                  <RefreshCw className="size-3" />
                  Remanejar
                </Button>
              )}
            </div>

            {redistributeSlot}

            {isLoadingInstallments ? (
              <Skeleton className="h-32 w-full" />
            ) : installments.length === 0 ? (
              <p className="text-sm text-muted-foreground text-center py-4">
                Nenhuma parcela encontrada.
              </p>
            ) : (
              <div className="rounded-md border overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-12">#</TableHead>
                      <TableHead>Valor</TableHead>
                      <TableHead>Vencimento</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="w-12" />
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {installments.map((inst) => (
                      <ExpenseInstallmentRow
                        key={inst.uuid}
                        installment={inst}
                        isPaying={payingUuid === inst.uuid}
                        isAdjusting={adjustingUuid === inst.uuid}
                        onTogglePayment={onTogglePayment}
                        onAdjust={onAdjustInstallment}
                      />
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </div>

          {linkedItems.length > 0 ? (
            <div className="space-y-2">
              <h4 className="text-sm font-semibold">
                Itens Vinculados ({linkedItems.length})
              </h4>
              <div className="rounded-md border divide-y divide-border">
                {linkedItems.map((item) => {
                  const delivery = item.delivery_status || "PENDING";
                  return (
                    <div
                      key={item.uuid}
                      className="flex items-center justify-between gap-3 px-3 py-2 text-sm"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="truncate font-medium">
                          {item.name}
                        </span>
                        <span className="font-mono text-xs text-muted-foreground shrink-0">
                          {item.quantity}x
                        </span>
                      </div>
                      <Badge variant="outline" className="text-[10px] shrink-0">
                        {DELIVERY_STATUS_LABELS[delivery] || delivery}
                      </Badge>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : null}
        </div>
      </SheetContent>
    </Sheet>
  );
}
