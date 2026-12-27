import { useCallback, useEffect, useRef } from "react";
import { useForm, type DefaultValues } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { z } from "zod";

import {
  useFinancesExpensesCreate,
  useFinancesCategoriesList,
  useFinancesExpensesContractsLookup,
} from "@/api/generated/v1/endpoints/finances/finances";
import { useSuppliersList } from "@/api/generated/v1/endpoints/suppliers/suppliers";
import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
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

export interface ExpenseInitialItem {
  uuid: string;
  name?: string | null;
  description?: string | null;
  supplier?: string | null;
  quantity?: number | null;
  estimated_unit_price?: string | number | null;
  estimated_total?: string | number | null;
}

export interface UseCreateExpenseFormProps {
  weddingUuid: string;
  open?: boolean;
  initialContract?: ExpenseInitialContract | null;
  initialItem?: ExpenseInitialItem | null;
  onOpenChange: (open: boolean) => void;
  onSuccess: (createdExpense?: ExpenseOut) => void;
}

function parseFiniteAmount(raw: string | number | null | undefined): number | undefined {
  if (raw === null || raw === undefined || raw === "") return undefined;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function buildExpenseDefaultValues(
  initialContract?: ExpenseInitialContract | null,
  initialItem?: ExpenseInitialItem | null,
): DefaultValues<CreateExpenseFormData> {
  if (initialContract) {
    const safeAmount = parseFiniteAmount(
      initialContract.effective_amount ?? initialContract.total_amount ?? null,
    );
    return {
      category: "",
      contract: initialContract.uuid,
      supplier: null,
      name: initialContract.name || "",
      description: initialContract.description || "",
      estimated_amount: safeAmount,
      actual_amount: safeAmount,
      num_installments: Math.min(
        24,
        Math.max(1, initialContract.installments_count ?? 1),
      ),
      first_due_date: new Date().toLocaleDateString("sv"),
    };
  }

  if (initialItem) {
    const rawUnit = parseFiniteAmount(initialItem.estimated_unit_price);
    const derivedTotal =
      rawUnit !== undefined
        ? Number((rawUnit * Math.max(1, initialItem.quantity ?? 1)).toFixed(2))
        : undefined;
    const safeAmount =
      parseFiniteAmount(initialItem.estimated_total) ?? derivedTotal;

    return {
      category: "",
      contract: null,
      supplier: initialItem.supplier ?? null,
      name: initialItem.name || "",
      description: initialItem.description || "",
      estimated_amount: safeAmount,
      actual_amount: safeAmount,
      num_installments: 1,
      first_due_date: new Date().toLocaleDateString("sv"),
    };
  }

  return {
    category: "",
    contract: null,
    supplier: null,
    name: "",
    description: "",
    estimated_amount: undefined,
    actual_amount: undefined,
    num_installments: 1,
    first_due_date: new Date().toLocaleDateString("sv"),
  };
}

/**
 * Hook para gerenciar a lógica do formulário de criação de despesa.
 * Encapsula formulário, busca de categorias, contratos e fornecedores,
 * pré-preenchimento opcional via contrato ou item logístico, mutação e reset.
 */
export function useCreateExpenseForm({
  weddingUuid,
  open = true,
  initialContract,
  initialItem,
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

  const { data: suppliersResponse } = useSuppliersList(undefined, {
    query: { enabled: open },
  });
  const suppliers = suppliersResponse?.data?.items || [];

  const form = useForm<CreateExpenseFormData>({
    resolver: zodResolver(FinancesExpensesCreateBody),
    defaultValues: buildExpenseDefaultValues(initialContract, initialItem),
  });

  const initialContractUuid = initialContract?.uuid ?? null;
  const initialItemUuid = initialItem?.uuid ?? null;
  const latestInitialRef = useRef({ initialContract, initialItem });
  latestInitialRef.current = { initialContract, initialItem };

  useEffect(() => {
    if (open) {
      form.reset(
        buildExpenseDefaultValues(
          latestInitialRef.current.initialContract,
          latestInitialRef.current.initialItem,
        ),
      );
    }
  }, [form, open, initialContractUuid, initialItemUuid]);

  const handleOpenChange = useCallback(
    (newOpen: boolean) => {
      if (!newOpen) {
        form.reset(buildExpenseDefaultValues(null, null));
      }
      onOpenChange(newOpen);
    },
    [form, onOpenChange],
  );

  const onSubmit = (data: CreateExpenseFormData) => {
    const sanitized: CreateExpenseFormData = data.contract
      ? { ...data, supplier: null }
      : data;

    mutate(
      { data: sanitized },
      createMutationCallbacks({
        successMsg: "Despesa criada com sucesso!",
        fallbackErrorMsg: "Erro ao criar despesa.",
        onSuccess: (response: { data?: ExpenseOut } | undefined) => {
          form.reset(buildExpenseDefaultValues(null, null));
          onSuccess(response?.data);
        },
      }),
    );
  };

  return {
    form,
    categories,
    contracts,
    suppliers,
    isPending,
    handleOpenChange,
    onSubmit,
  };
}
