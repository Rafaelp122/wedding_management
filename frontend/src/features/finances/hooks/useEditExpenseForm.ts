import { useCallback, useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { z } from "zod";

import {
  useFinancesExpensesUpdate,
  useFinancesExpensesContractsLookup,
} from "@/api/generated/v1/endpoints/finances/finances";
import { useSuppliersList } from "@/api/generated/v1/endpoints/suppliers/suppliers";
import { FinancesExpensesUpdateBody } from "@/api/generated/v1/zod/finances/finances";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import { buildPatchPayload } from "@/lib/patch-payload";
import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";

export type EditExpenseFormData = z.input<typeof FinancesExpensesUpdateBody>;

export interface UseEditExpenseFormProps {
  expense: ExpenseOut;
  weddingUuid: string;
  open?: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

/**
 * Hook para gerenciar o formulário de edição de despesa.
 * Encapsula formulário, busca de contratos disponíveis, cálculo de campos alterados (PATCH payload)
 * via `buildPatchPayload` e controle de bloqueio de edição quando há parcelas pagas.
 *
 * @param props Propriedades de configuração incluindo despesa a editar e callbacks.
 * @returns Instância do formulário, lista de contratos, flag de bloqueio `hasPaid` e handlers.
 */
export function useEditExpenseForm({
  expense,
  weddingUuid,
  open,
  onOpenChange,
  onSuccess,
}: UseEditExpenseFormProps) {
  const { mutate, isPending } = useFinancesExpensesUpdate();

  const { data: contractsResponse } = useFinancesExpensesContractsLookup({
    wedding_id: weddingUuid,
    limit: 100,
  });
  const contracts = contractsResponse?.data?.items || [];

  const { data: suppliersResponse } = useSuppliersList(undefined, {
    query: { enabled: open !== false },
  });
  const suppliers = suppliersResponse?.data?.items || [];

  const hasPaid = (expense.paid_installments_count ?? 0) > 0;

  const form = useForm<EditExpenseFormData>({
    resolver: zodResolver(FinancesExpensesUpdateBody),
    defaultValues: {
      name: expense.name || "",
      description: expense.description || "",
      estimated_amount: Number(expense.estimated_amount) || 0,
      actual_amount: Number(expense.actual_amount) || 0,
      contract: expense.contract || null,
      supplier: expense.contract ? null : (expense.supplier || null),
    },
  });

  useEffect(() => {
    if (open !== false) {
      form.reset({
        name: expense.name || "",
        description: expense.description || "",
        estimated_amount: Number(expense.estimated_amount) || 0,
        actual_amount: Number(expense.actual_amount) || 0,
        contract: expense.contract || null,
        supplier: expense.contract ? null : (expense.supplier || null),
      });
    }
  }, [form, expense, open]);

  const handleOpenChange = useCallback(
    (newOpen: boolean) => {
      onOpenChange(newOpen);
    },
    [onOpenChange],
  );

  const onSubmit = (data: EditExpenseFormData) => {
    const nextContract = data.contract || null;
    const nextSupplier = nextContract ? null : (data.supplier || null);
    const original: Record<string, unknown> = {
      name: expense.name || "",
      description: expense.description || "",
      estimated_amount: Number(expense.estimated_amount) || 0,
      actual_amount: Number(expense.actual_amount) || 0,
      contract: expense.contract || null,
      supplier: expense.contract ? null : (expense.supplier || null),
    };
    const modified: Record<string, unknown> = {
      name: data.name,
      description: data.description,
      estimated_amount: Number(data.estimated_amount) || 0,
      actual_amount: Number(data.actual_amount) || 0,
      contract: nextContract,
      supplier: nextSupplier,
    };
    const payload = buildPatchPayload(original, modified, [
      "name",
      "description",
      "estimated_amount",
      "actual_amount",
      "contract",
      "supplier",
    ]);

    mutate(
      { uuid: expense.uuid, data: payload },
      createMutationCallbacks({
        successMsg: "Despesa atualizada com sucesso!",
        fallbackErrorMsg: "Erro ao atualizar despesa.",
        onSuccess: () => onSuccess(),
      }),
    );
  };

  return {
    form,
    contracts,
    suppliers,
    hasPaid,
    isPending,
    handleOpenChange,
    onSubmit,
  };
}
