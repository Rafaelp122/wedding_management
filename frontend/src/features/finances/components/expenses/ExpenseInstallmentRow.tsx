import { useState } from "react";
import { Check, Pencil, X } from "lucide-react";

import type { InstallmentOut } from "@/api/generated/v1/models/installmentOut";
import { formatCurrencyBR, formatDateBR } from "@/lib/formatters";

import { TableCell, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import { installmentStatusBadge } from "./constants";

interface ExpenseInstallmentRowProps {
  installment: InstallmentOut;
  isPaying: boolean;
  isAdjusting?: boolean;
  onTogglePayment: (uuid: string, isPaid: boolean) => void;
  onAdjust?: (
    uuid: string,
    payload: { amount?: string; due_date?: string },
  ) => Promise<void> | void;
}

export function ExpenseInstallmentRow({
  installment,
  isPaying,
  isAdjusting = false,
  onTogglePayment,
  onAdjust,
}: ExpenseInstallmentRowProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [editAmount, setEditAmount] = useState(String(installment.amount));
  const [editDueDate, setEditDueDate] = useState(
    installment.due_date.slice(0, 10),
  );

  const st = installmentStatusBadge[installment.status] ?? {
    variant: "outline" as const,
    label: installment.status,
    icon: null,
  };
  const isPaid = installment.status === "PAID";

  const handleStartEdit = () => {
    setEditAmount(String(installment.amount));
    setEditDueDate(installment.due_date.slice(0, 10));
    setIsEditing(true);
  };

  const handleSaveEdit = async () => {
    if (!onAdjust) return;
    await onAdjust(installment.uuid, {
      amount: editAmount,
      due_date: editDueDate,
    });
    setIsEditing(false);
  };

  return (
    <TableRow key={installment.uuid}>
      <TableCell className="font-medium text-xs">
        {installment.installment_number}
      </TableCell>
      <TableCell className="text-sm tabular-nums">
        {isEditing ? (
          <Input
            type="number"
            step="0.01"
            min="0"
            value={editAmount}
            onChange={(e) => setEditAmount(e.target.value)}
            className="h-7 w-24 text-xs"
            aria-label={`Valor da parcela ${installment.installment_number}`}
          />
        ) : (
          `R$ ${formatCurrencyBR(Number(installment.amount))}`
        )}
      </TableCell>
      <TableCell className="text-xs text-muted-foreground tabular-nums">
        {isEditing ? (
          <Input
            type="date"
            value={editDueDate}
            onChange={(e) => setEditDueDate(e.target.value)}
            className="h-7 w-32 text-xs"
            aria-label={`Vencimento da parcela ${installment.installment_number}`}
          />
        ) : (
          formatDateBR(installment.due_date)
        )}
      </TableCell>
      <TableCell>
        <Badge variant={st.variant} className="text-[10px] h-5">
          {st.icon}
          {st.label}
        </Badge>
      </TableCell>
      <TableCell>
        <div className="flex items-center justify-end gap-1">
          {isEditing ? (
            <>
              <Button
                size="icon"
                variant="outline"
                className="h-7 w-7"
                onClick={handleSaveEdit}
                disabled={isAdjusting}
                aria-label="Salvar ajuste da parcela"
              >
                <Check className="size-3.5" />
              </Button>
              <Button
                size="icon"
                variant="ghost"
                className="h-7 w-7"
                onClick={() => setIsEditing(false)}
                disabled={isAdjusting}
                aria-label="Cancelar ajuste da parcela"
              >
                <X className="size-3.5" />
              </Button>
            </>
          ) : (
            <>
              {!isPaid && onAdjust ? (
                <Button
                  size="icon"
                  variant="ghost"
                  className="h-7 w-7 text-muted-foreground hover:text-foreground"
                  onClick={handleStartEdit}
                  disabled={isPaying || isAdjusting}
                  aria-label={`Ajustar parcela ${installment.installment_number}`}
                >
                  <Pencil className="size-3.5" />
                </Button>
              ) : null}
              <Button
                size="sm"
                variant={isPaid ? "destructive" : "outline"}
                className="h-7 text-xs"
                onClick={() => onTogglePayment(installment.uuid, isPaid)}
                disabled={isPaying || isAdjusting}
              >
                {isPaid ? (
                  <>
                    <X className="size-3 mr-0.5" />
                    Desmarcar
                  </>
                ) : (
                  "Marcar como Pago"
                )}
              </Button>
            </>
          )}
        </div>
      </TableCell>
    </TableRow>
  );
}
