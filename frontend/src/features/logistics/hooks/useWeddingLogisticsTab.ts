import { useCallback, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  getLogisticsItemsListQueryKey,
  getLogisticsItemsSummaryGetQueryKey,
  useLogisticsItemsComplete,
  useLogisticsItemsDelete,
  useLogisticsItemsDeliver,
  useLogisticsItemsDiscard,
  useLogisticsItemsInclude,
  useLogisticsItemsList,
  useLogisticsItemsReopen,
  useLogisticsItemsReturn,
  useLogisticsItemsRevertToPending,
  useLogisticsItemsStart,
  useLogisticsItemsSummaryGet,
  useLogisticsItemsTransitionProcurement,
} from "@/api/generated/v1/endpoints/logistics/logistics";
import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";

export const WEDDING_LOGISTICS_PAGE_SIZE = 10;

export type ScopeFilter = "all" | "INCLUDED" | "DESIRED" | "DISCARDED";

/**
 * Hook orquestrador (Smart) da aba de Logística focada exclusivamente em SupplyItem.
 * Controla paginação server-side (10/página), filtros em 4 dimensões e mutações.
 */
export function useWeddingLogisticsTab(weddingUuid: string) {
  const queryClient = useQueryClient();

  const [scopeFilter, setScopeFilter] = useState<ScopeFilter>("all");
  const [procurementFilter, setProcurementFilter] = useState<string>("all");
  const [acquisitionFilter, setAcquisitionFilter] = useState<string>("all");
  const [deliveryFilter, setDeliveryFilter] = useState<string>("all");
  const [search, setSearch] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [editItem, setEditItem] = useState<ItemOut | null>(null);
  const [discardItemTarget, setDiscardItemTarget] = useState<ItemOut | null>(
    null,
  );
  const [deletingItem, setDeletingItem] = useState<ItemOut | null>(null);

  const pagination = usePagination(WEDDING_LOGISTICS_PAGE_SIZE);
  const { resetPage } = pagination;

  const handleScopeChange = useCallback(
    (value: ScopeFilter) => {
      setScopeFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleProcurementChange = useCallback(
    (value: string) => {
      setProcurementFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleAcquisitionChange = useCallback(
    (value: string) => {
      setAcquisitionFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleDeliveryChange = useCallback(
    (value: string) => {
      setDeliveryFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleSearchChange = useCallback(
    (value: string) => {
      setSearch(value);
      resetPage();
    },
    [resetPage],
  );

  const listParams = useMemo(
    () => ({
      wedding_id: weddingUuid,
      limit: pagination.limit,
      offset: pagination.offset,
      ...(scopeFilter !== "all" ? { scope_status: scopeFilter } : {}),
      ...(procurementFilter !== "all"
        ? { procurement_status: procurementFilter }
        : {}),
      ...(acquisitionFilter !== "all" ? { status: acquisitionFilter } : {}),
      ...(deliveryFilter !== "all" ? { delivery_status: deliveryFilter } : {}),
      ...(search.trim() ? { search: search.trim() } : {}),
    }),
    [
      weddingUuid,
      pagination.limit,
      pagination.offset,
      scopeFilter,
      procurementFilter,
      acquisitionFilter,
      deliveryFilter,
      search,
    ],
  );

  const {
    data: itemsResponse,
    isLoading,
    isFetching,
    error,
    refetch,
  } = useLogisticsItemsList(listParams, {
    query: { enabled: Boolean(weddingUuid) },
  });

  const { data: summaryResponse } = useLogisticsItemsSummaryGet(
    { wedding_id: weddingUuid },
    { query: { enabled: Boolean(weddingUuid) } },
  );

  const invalidateItems = useCallback(() => {
    queryClient.invalidateQueries({
      queryKey: getLogisticsItemsListQueryKey(),
    });
    queryClient.invalidateQueries({
      queryKey: getLogisticsItemsSummaryGetQueryKey(),
    });
  }, [queryClient]);

  const { mutate: deleteItem, isPending: isDeleting } = useLogisticsItemsDelete();
  const { mutate: startItem } = useLogisticsItemsStart();
  const { mutate: completeItem } = useLogisticsItemsComplete();
  const { mutate: reopenItem } = useLogisticsItemsReopen();
  const { mutate: revertItem } = useLogisticsItemsRevertToPending();
  const { mutate: discardItem, isPending: isDiscarding } =
    useLogisticsItemsDiscard();
  const { mutate: includeItem } = useLogisticsItemsInclude();
  const { mutate: deliverItem } = useLogisticsItemsDeliver();
  const { mutate: returnItem } = useLogisticsItemsReturn();
  const { mutate: transitionProcurement } =
    useLogisticsItemsTransitionProcurement();

  const items = itemsResponse?.data?.items ?? [];
  const totalCount = itemsResponse?.data?.count ?? 0;
  const summary = summaryResponse?.data;

  const paginationInfo = getPaginationInfo(
    pagination.page,
    pagination.pageSize,
    totalCount,
  );

  const handleStart = (item: ItemOut) => {
    startItem(
      { uuid: item.uuid },
      createMutationCallbacks({
        successMsg: "Aquisição do item iniciada!",
        fallbackErrorMsg: "Erro ao iniciar aquisição.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleComplete = (item: ItemOut) => {
    completeItem(
      { uuid: item.uuid },
      createMutationCallbacks({
        successMsg: "Item concluído com sucesso!",
        fallbackErrorMsg: "Erro ao concluir item.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleReopen = (item: ItemOut) => {
    reopenItem(
      { uuid: item.uuid },
      createMutationCallbacks({
        successMsg: "Item reaberto com sucesso!",
        fallbackErrorMsg: "Erro ao reabrir item.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleRevertToPending = (item: ItemOut) => {
    revertItem(
      { uuid: item.uuid },
      createMutationCallbacks({
        successMsg: "Item retornado para pendente!",
        fallbackErrorMsg: "Erro ao retornar item para pendente.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleInclude = (item: ItemOut) => {
    includeItem(
      { uuid: item.uuid },
      createMutationCallbacks({
        successMsg: "Item reintegrado ao escopo com sucesso!",
        fallbackErrorMsg: "Erro ao reintegrar item.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleDeliver = (item: ItemOut) => {
    deliverItem(
      { uuid: item.uuid },
      createMutationCallbacks({
        successMsg: "Item marcado como entregue!",
        fallbackErrorMsg: "Erro ao marcar entrega.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleReturn = (item: ItemOut) => {
    returnItem(
      { uuid: item.uuid },
      createMutationCallbacks({
        successMsg: "Item marcado como devolvido!",
        fallbackErrorMsg: "Erro ao registrar devolução.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleTransitionProcurement = (
    item: ItemOut,
    procurementStatus: string,
  ) => {
    transitionProcurement(
      {
        uuid: item.uuid,
        data: { procurement_status: procurementStatus },
      },
      createMutationCallbacks({
        successMsg: "Status de cotação atualizado!",
        fallbackErrorMsg: "Erro ao atualizar cotação.",
        onSuccess: invalidateItems,
      }),
    );
  };

  const handleConfirmDiscard = (reason: string, onDone: () => void) => {
    if (!discardItemTarget) return;
    discardItem(
      {
        uuid: discardItemTarget.uuid,
        data: { rejection_reason: reason },
      },
      createMutationCallbacks({
        successMsg: "Item descartado do escopo com sucesso!",
        fallbackErrorMsg: "Erro ao descartar item.",
        onSuccess: () => {
          setDiscardItemTarget(null);
          onDone();
          invalidateItems();
        },
      }),
    );
  };

  const handleConfirmDelete = () => {
    if (!deletingItem) return;
    deleteItem(
      { uuid: deletingItem.uuid },
      createMutationCallbacks({
        successMsg: "Item excluído com sucesso!",
        fallbackErrorMsg: "Erro ao excluir item.",
        onSuccess: () => {
          setDeletingItem(null);
          invalidateItems();
        },
      }),
    );
  };

  return {
    items,
    totalCount,
    summary,
    isLoading,
    isFetching,
    error,
    refetch,
    pagination,
    paginationInfo,
    scopeFilter,
    setScopeFilter: handleScopeChange,
    procurementFilter,
    setProcurementFilter: handleProcurementChange,
    acquisitionFilter,
    setAcquisitionFilter: handleAcquisitionChange,
    deliveryFilter,
    setDeliveryFilter: handleDeliveryChange,
    search,
    setSearch: handleSearchChange,
    createOpen,
    setCreateOpen,
    editItem,
    setEditItem,
    discardItemTarget,
    setDiscardItemTarget,
    deletingItem,
    setDeletingItem,
    isDeleting,
    isDiscarding,
    handleStart,
    handleComplete,
    handleReopen,
    handleRevertToPending,
    handleInclude,
    handleDeliver,
    handleReturn,
    handleTransitionProcurement,
    handleConfirmDiscard,
    handleConfirmDelete,
    invalidateItems,
  };
}
