import { useState } from "react";
import { toast } from "sonner";
import { useQueryClient } from "@tanstack/react-query";

import { useFinancesExpensesRenegotiate } from "@/api/generated/v1/endpoints/finances/finances";
import { getApiErrorInfo } from "@/api/error-utils";
import { invalidateWeddingFinanceQueries } from "@/features/finances/utils/invalidateFinanceQueries";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface ExpenseRedistributeFormProps {
  expenseUuid: string;
  weddingUuid?: string;
  currentCount: number;
  firstExistingDate: string | null;
  onSuccess?: () => void;
}

export function ExpenseRedistributeForm({
  expenseUuid,
  weddingUuid,
  currentCount,
  firstExistingDate,
  onSuccess,
}: ExpenseRedistributeFormProps) {
  const queryClient = useQueryClient();
  const renegotiateMutation = useFinancesExpensesRenegotiate();

  const [numInstallments, setNumInstallments] = useState(
    Math.min(24, Math.max(1, currentCount || 1)),
  );
  const [firstDueDate, setFirstDueDate] = useState(
    () => firstExistingDate ?? new Date().toLocaleDateString("sv"),
  );

  const handleApply = async () => {
    try {
      await renegotiateMutation.mutateAsync({
        uuid: expenseUuid,
        data: {
          num_installments: numInstallments,
          first_due_date: firstDueDate || null,
        },
      });
      toast.success("Parcelas remanejadas com sucesso!");
      invalidateWeddingFinanceQueries(queryClient, weddingUuid, expenseUuid);
      onSuccess?.();
    } catch (error) {
      const { message } = getApiErrorInfo(error, "Erro ao remanejar parcelas.");
      toast.error(message);
    }
  };

  return (
    <div className="rounded-md border bg-muted/30 p-3 mb-3 space-y-2">
      <div className="flex flex-col sm:flex-row sm:items-end gap-2">
        <div className="flex-1">
          <label className="text-xs font-medium">Nº de Parcelas</label>
          <Input
            type="number"
            min={1}
            max={24}
            value={numInstallments}
            onChange={(e) =>
              setNumInstallments(
                Math.min(24, Math.max(1, Number(e.target.value) || 1)),
              )
            }
            className="h-8 text-sm"
          />
        </div>
        <div className="flex-1">
          <label className="text-xs font-medium">Venc. 1ª Parcela</label>
          <Input
            type="date"
            value={firstDueDate}
            onChange={(e) => setFirstDueDate(e.target.value)}
            className="h-8 text-sm"
          />
        </div>
        <Button
          size="sm"
          className="h-8 text-xs"
          onClick={handleApply}
          disabled={renegotiateMutation.isPending}
        >
          Aplicar
        </Button>
      </div>
    </div>
  );
}
