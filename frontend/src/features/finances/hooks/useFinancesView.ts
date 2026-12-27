import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";

import {
  useFinancesExpensesList,
  useFinancesExpensesRead,
  useFinancesSummaryRead,
} from "@/api/generated/v1/endpoints/finances/finances";
import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
import { useWeddingBudget } from "@/features/finances/hooks/useBudget";
import { invalidateWeddingFinanceQueries } from "@/features/finances/utils/invalidateFinanceQueries";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";

export const WEDDING_EXPENSES_PAGE_SIZE = 10;

export type ExpenseStatusFilter =
  | "all"
  | "OVERDUE"
  | "PENDING"
  | "PARTIALLY_PAID"
  | "SETTLED";

/**
 * Hook orquestrador (Smart) da aba Finanças no detalhe do casamento.
 * Centraliza resumo consolidado, filtros server-side, paginação de 10 despesas,
 * deep link `?expense_id=` e modais de operação.
 */
export function useFinancesView(weddingUuid: string) {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const expenseIdParam = searchParams.get("expense_id");
  const openedExpenseRef = useRef<string | null>(null);

  const [statusFilter, setStatusFilter] = useState<ExpenseStatusFilter>("all");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [chartOpen, setChartOpen] = useState(false);

  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [editingExpense, setEditingExpense] = useState<ExpenseOut | null>(null);
  const [deletingExpense, setDeletingExpense] = useState<ExpenseOut | null>(null);
  const [detailExpense, setDetailExpense] = useState<ExpenseOut | null>(null);

  const pagination = usePagination(WEDDING_EXPENSES_PAGE_SIZE);
  const { resetPage } = pagination;

  const budgetState = useWeddingBudget(weddingUuid);

  const { data: summaryResponse, isLoading: isSummaryLoading } =
    useFinancesSummaryRead(
      { wedding_id: weddingUuid },
      { query: { enabled: Boolean(weddingUuid) } },
    );

  const expensesParams = useMemo(
    () => ({
      wedding_id: weddingUuid,
      limit: pagination.limit,
      offset: pagination.offset,
      ...(statusFilter !== "all" ? { status: statusFilter } : {}),
      ...(categoryFilter !== "all" ? { category_id: categoryFilter } : {}),
      ...(search.trim() ? { search: search.trim() } : {}),
    }),
    [weddingUuid, pagination.limit, pagination.offset, statusFilter, categoryFilter, search],
  );

  const { data: expensesResponse, isLoading: isExpensesLoading } =
    useFinancesExpensesList(expensesParams);

  const { data: fetchedExpenseResponse } = useFinancesExpensesRead(
    expenseIdParam ?? "",
    {
      query: {
        enabled: Boolean(expenseIdParam) && detailExpense?.uuid !== expenseIdParam,
      },
    },
  );

  const expenses = useMemo(
    () => expensesResponse?.data?.items ?? [],
    [expensesResponse?.data?.items],
  );
  const totalCount = expensesResponse?.data?.count ?? 0;

  const paginationInfo = useMemo(
    () =>
      getPaginationInfo(
        pagination.page,
        WEDDING_EXPENSES_PAGE_SIZE,
        totalCount,
      ),
    [pagination.page, totalCount],
  );

  useEffect(() => {
    if (expenseIdParam && openedExpenseRef.current !== expenseIdParam) {
      const found = expenses.find((item) => item.uuid === expenseIdParam);
      if (found) {
        setDetailExpense(found);
        openedExpenseRef.current = expenseIdParam;
      } else if (fetchedExpenseResponse?.data) {
        setDetailExpense(fetchedExpenseResponse.data);
        openedExpenseRef.current = expenseIdParam;
      }
    }
  }, [expenseIdParam, expenses, fetchedExpenseResponse]);

  const handleStatusFilterChange = useCallback(
    (nextStatus: ExpenseStatusFilter) => {
      setStatusFilter(nextStatus);
      resetPage();
    },
    [resetPage],
  );

  const handleCategoryFilterChange = useCallback(
    (nextCategory: string) => {
      setCategoryFilter(nextCategory);
      resetPage();
    },
    [resetPage],
  );

  const handleSearchChange = useCallback(
    (nextSearch: string) => {
      setSearch(nextSearch);
      resetPage();
    },
    [resetPage],
  );

  const handleFinanceChanged = useCallback(() => {
    invalidateWeddingFinanceQueries(queryClient, weddingUuid);
  }, [queryClient, weddingUuid]);

  const handleExpenseCreated = useCallback(() => {
    setCreateDialogOpen(false);
    handleFinanceChanged();
  }, [handleFinanceChanged]);

  return {
    ...budgetState,
    summary: summaryResponse?.data,
    isSummaryLoading: isSummaryLoading || budgetState.isLoading,
    expenses,
    totalCount,
    isExpensesLoading,
    pagination,
    paginationInfo,
    statusFilter,
    categoryFilter,
    search,
    chartOpen,
    setChartOpen,
    createDialogOpen,
    setCreateDialogOpen,
    editingExpense,
    setEditingExpense,
    deletingExpense,
    setDeletingExpense,
    detailExpense,
    setDetailExpense,
    handleStatusFilterChange,
    handleCategoryFilterChange,
    handleSearchChange,
    handleFinanceChanged,
    handleExpenseCreated,
  };
}
