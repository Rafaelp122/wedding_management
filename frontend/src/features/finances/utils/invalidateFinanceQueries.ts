import type { QueryClient } from "@tanstack/react-query";

import { getDashboardWeddingQueryKey } from "@/api/generated/v1/endpoints/dashboard/dashboard";
import {
  getFinancesBudgetsForWeddingQueryKey,
  getFinancesCategoriesListQueryKey,
  getFinancesExpensesListQueryKey,
  getFinancesExpensesReadQueryKey,
  getFinancesInstallmentsListQueryKey,
  getFinancesSummaryReadQueryKey,
} from "@/api/generated/v1/endpoints/finances/finances";
import { getWeddingsReadQueryKey } from "@/api/generated/v1/endpoints/weddings/weddings";

/**
 * Invalida todas as queries financeiras e de visão geral afetadas por mutações
 * em orçamento, categorias, despesas ou parcelas de um casamento.
 */
export function invalidateWeddingFinanceQueries(
  queryClient: QueryClient,
  weddingUuid?: string,
  expenseUuid?: string,
): void {
  if (expenseUuid) {
    queryClient.invalidateQueries({
      queryKey: getFinancesInstallmentsListQueryKey({ expense_id: expenseUuid }),
    });
    queryClient.invalidateQueries({
      queryKey: getFinancesExpensesReadQueryKey(expenseUuid),
    });
  }

  // Prefixo base garante invalidação de qualquer filtro/página ativa da listagem
  queryClient.invalidateQueries({
    queryKey: getFinancesExpensesListQueryKey(),
  });

  if (weddingUuid) {
    queryClient.invalidateQueries({
      queryKey: getFinancesBudgetsForWeddingQueryKey(weddingUuid),
    });
    queryClient.invalidateQueries({
      queryKey: getFinancesCategoriesListQueryKey({ wedding_id: weddingUuid }),
    });
    queryClient.invalidateQueries({
      queryKey: getFinancesSummaryReadQueryKey({ wedding_id: weddingUuid }),
    });
    queryClient.invalidateQueries({
      queryKey: getDashboardWeddingQueryKey(weddingUuid),
    });
    queryClient.invalidateQueries({
      queryKey: getWeddingsReadQueryKey(weddingUuid),
    });
  }
}
