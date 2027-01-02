import { useState } from "react";
import { toast } from "sonner";
import { useQueryClient } from "@tanstack/react-query";

import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
import {
  useFinancesInstallmentsList,
  useFinancesInstallmentsMarkAsPaid,
  useFinancesInstallmentsUnmarkAsPaid,
  useFinancesInstallmentsAdjust,
  useFinancesExpensesRead,
} from "@/api/generated/v1/endpoints/finances/finances";
import { useLogisticsItemsList } from "@/api/generated/v1/endpoints/logistics/logistics";
import { getApiErrorInfo } from "@/api/error-utils";
import { invalidateWeddingFinanceQueries } from "@/features/finances/utils/invalidateFinanceQueries";

import { ExpenseDetailSheetPresenter } from "./ExpenseDetailSheetPresenter";
import { ExpenseRedistributeForm } from "./ExpenseRedistributeForm";

interface ExpenseDetailSheetProps {
  expense: ExpenseOut;
  weddingUuid?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ExpenseDetailSheet({
  expense,
  weddingUuid,
  open,
  onOpenChange,
}: ExpenseDetailSheetProps) {
  const queryClient = useQueryClient();
  const [payingUuid, setPayingUuid] = useState<string | null>(null);
  const [adjustingUuid, setAdjustingUuid] = useState<string | null>(null);
  const [showRedistribute, setShowRedistribute] = useState(false);

  const effectiveWeddingUuid = weddingUuid ?? expense.wedding;

  const { data: liveExpenseResponse } = useFinancesExpensesRead(expense.uuid);
  const liveExpense = liveExpenseResponse?.data ?? expense;

  const { data: installmentsResponse, isLoading: isLoadingInstallments } =
    useFinancesInstallmentsList({ expense_id: liveExpense.uuid });

  const { data: linkedItemsResponse } = useLogisticsItemsList(
    { expense_id: liveExpense.uuid, limit: 100 },
    { query: { enabled: open } },
  );
  const linkedItems = linkedItemsResponse?.data?.items ?? [];

  const markAsPaidMutation = useFinancesInstallmentsMarkAsPaid();
  const unmarkAsPaidMutation = useFinancesInstallmentsUnmarkAsPaid();
  const adjustMutation = useFinancesInstallmentsAdjust();

  const installments = installmentsResponse?.data?.items || [];

  const togglePayment = async (uuid: string, isPaid: boolean) => {
    setPayingUuid(uuid);
    try {
      if (isPaid) {
        await unmarkAsPaidMutation.mutateAsync({ uuid });
        toast.success("Parcela desmarcada como paga.");
      } else {
        await markAsPaidMutation.mutateAsync({ uuid });
        toast.success("Parcela marcada como paga!");
      }
      invalidateWeddingFinanceQueries(
        queryClient,
        effectiveWeddingUuid,
        liveExpense.uuid,
      );
    } catch (error) {
      const action = isPaid ? "desmarcar" : "marcar";
      const { message } = getApiErrorInfo(error, `Erro ao ${action} parcela.`);
      toast.error(message);
    } finally {
      setPayingUuid(null);
    }
  };

  const handleAdjustInstallment = async (
    uuid: string,
    payload: { amount?: string; due_date?: string },
  ) => {
    setAdjustingUuid(uuid);
    try {
      await adjustMutation.mutateAsync({
        uuid,
        data: {
          amount: payload.amount || null,
          due_date: payload.due_date || null,
        },
      });
      toast.success("Parcela ajustada com sucesso!");
      invalidateWeddingFinanceQueries(
        queryClient,
        effectiveWeddingUuid,
        liveExpense.uuid,
      );
    } catch (error) {
      const { message } = getApiErrorInfo(error, "Erro ao ajustar parcela.");
      toast.error(message);
    } finally {
      setAdjustingUuid(null);
    }
  };

  return (
    <ExpenseDetailSheetPresenter
      expense={liveExpense}
      installments={installments}
      linkedItems={linkedItems}
      open={open}
      onOpenChange={onOpenChange}
      isLoadingInstallments={isLoadingInstallments}
      payingUuid={payingUuid}
      adjustingUuid={adjustingUuid}
      onTogglePayment={togglePayment}
      onAdjustInstallment={handleAdjustInstallment}
      onToggleRedistribute={() => setShowRedistribute((prev) => !prev)}
      redistributeSlot={
        showRedistribute ? (
          <ExpenseRedistributeForm
            expenseUuid={liveExpense.uuid}
            weddingUuid={effectiveWeddingUuid}
            currentCount={liveExpense.installments_count ?? 0}
            firstExistingDate={
              installments[0]?.due_date.slice(0, 10) ?? null
            }
            onSuccess={() => setShowRedistribute(false)}
          />
        ) : null
      }
    />
  );
}
