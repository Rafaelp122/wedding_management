import { useCallback, useEffect } from "react";
import { useForm, type DefaultValues } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { z } from "zod";

import {
  useFinancesExpensesCreate,
  useFinancesCategoriesList,
  useFinancesExpensesContractsLookup,
} from "@/api/generated/v1/endpoints/finances/finances";
import { FinancesExpensesCreateBody } from "@/api/generated/v1/zod/finances/finances";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";

export type CreateExpenseFormData = z.input<typeof FinancesExpensesCreateBody>;

export interface ExpenseInitialContract {
  uuid: string;
  name?: string | null;
  description?: string | null;
  effective_amount?: string | number | null;
  total_amount?: string | number | null;
  installments_count?: number | null;
}

export interface UseCreateExpenseFormProps {
  weddingUuid: string;
  open?: boolean;
  initialContract?: ExpenseInitialContract | null;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

function buildExpenseDefaultValues(
  initialContract?: ExpenseInitialContract | null,
): DefaultValues<CreateExpenseFormData> {
  const rawAmount =
    initialContract?.effective_amount ?? initialContract?.total_amount ?? null;
  const parsedAmount =
    rawAmount !== null && rawAmount !== undefined && rawAmount !== ""
      ? Number(rawAmount)
      : undefined;
  const safeAmount =
    parsedAmount !== undefined && Number.isFinite(parsedAmount)
      ? parsedAmount
      : undefined;

  return {
    category: "",
    contract: initialContract?.uuid ?? null,
    name: initialContract?.name || "",
    description: initialContract?.description || "",
    estimated_amount: safeAmount,
    actual_amount: safeAmount,
    num_installments: Math.min(
      24,
      Math.max(1, initialContract?.installments_count ?? 1),
    ),
    first_due_date: new Date().toLocaleDateString("sv"),
  };
}

/**
 * Hook para gerenciar a lógica do formulário de criação de despesa.
 * Encapsula formulário, busca de categorias e contratos para seleção,
 * pré-preenchimento opcional via contrato, mutação e reset de estado.
 */
export function useCreateExpenseForm({
  weddingUuid,
  open = true,
  initialContract,
  onOpenChange,
  onSuccess,
}: UseCreateExpenseFormProps) {
  const { mutate, isPending } = useFinancesExpensesCreate();

  const { data: categoriesResponse } = useFinancesCategoriesList({
    wedding_id: weddingUuid,
  });
  const categories = categoriesResponse?.data?.items || [];

  const { data: contractsResponse } = useFinancesExpensesContractsLookup({
    wedding_id: weddingUuid,
    limit: 100,
  });
  const contracts = contractsResponse?.data?.items || [];

  const form = useForm<CreateExpenseFormData>({
    resolver: zodResolver(FinancesExpensesCreateBody),
    defaultValues: buildExpenseDefaultValues(initialContract),
  });

  useEffect(() => {
    if (open) {
      form.reset(buildExpenseDefaultValues(initialContract));
    }
  }, [form, initialContract, open]);

  const handleOpenChange = useCallback(
    (newOpen: boolean) => {
      if (!newOpen) {
        form.reset(buildExpenseDefaultValues(null));
      }
      onOpenChange(newOpen);
    },
    [form, onOpenChange],
  );

  const onSubmit = (data: CreateExpenseFormData) => {
    mutate(
      { data },
      createMutationCallbacks({
        successMsg: "Despesa criada com sucesso!",
        fallbackErrorMsg: "Erro ao criar despesa.",
        onSuccess: () => {
          form.reset(buildExpenseDefaultValues(null));
          onSuccess();
        },
      }),
    );
  };

  return {
    form,
    categories,
    contracts,
    isPending,
    handleOpenChange,
    onSubmit,
  };
}
