import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";

import {
  getContractsListQueryKey,
  getContractsSummaryGetQueryKey,
  useContractsDelete,
  useContractsList,
  useContractsSummaryGet,
} from "@/api/generated/v1/endpoints/contracts/contracts";
import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";

export const WEDDING_CONTRACTS_PAGE_SIZE = 10;

export type ContractTypeFilter = "all" | "SUPPLIER" | "PLANNER";
export type ContractStatusFilter =
  | "all"
  | "DRAFT"
  | "PENDING"
  | "SIGNED"
  | "CANCELED";

/**
 * Hook orquestrador (Smart) da aba de Contratos no detalhe do casamento.
 * Gerencia filtros server-side, paginação de 10 itens, deep link `?contract_id=`
 * e modais de criação, detalhe, cancelamento e exclusão.
 */
export function useWeddingContractsTab(weddingUuid: string) {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const contractIdParam = searchParams.get("contract_id");
  const openedContractRef = useRef<string | null>(null);

  const [typeFilter, setTypeFilter] = useState<ContractTypeFilter>("all");
  const [statusFilter, setStatusFilter] = useState<ContractStatusFilter>("all");
  const [search, setSearch] = useState("");
  const [detailContractUuid, setDetailContractUuid] = useState<string | null>(
    contractIdParam,
  );
  const [uploadOpen, setUploadOpen] = useState(false);
  const [cancelingContract, setCancelingContract] = useState<ContractOut | null>(
    null,
  );
  const [deletingContract, setDeletingContract] = useState<ContractOut | null>(
    null,
  );

  useEffect(() => {
    if (contractIdParam && openedContractRef.current !== contractIdParam) {
      setDetailContractUuid(contractIdParam);
      openedContractRef.current = contractIdParam;
    }
  }, [contractIdParam]);

  const pagination = usePagination(WEDDING_CONTRACTS_PAGE_SIZE);
  const { resetPage } = pagination;

  const handleTypeChange = useCallback(
    (value: ContractTypeFilter) => {
      setTypeFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleStatusChange = useCallback(
    (value: ContractStatusFilter) => {
      setStatusFilter(value);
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
      ...(typeFilter !== "all" ? { contract_type: typeFilter } : {}),
      ...(statusFilter !== "all" ? { status: statusFilter } : {}),
      ...(search.trim() ? { search: search.trim() } : {}),
    }),
    [weddingUuid, pagination.limit, pagination.offset, typeFilter, statusFilter, search],
  );

  const {
    data: contractsResponse,
    isLoading,
    isFetching,
    error,
    refetch,
  } = useContractsList(listParams, {
    query: { enabled: Boolean(weddingUuid) },
  });

  const { data: summaryResponse } = useContractsSummaryGet(
    { wedding_id: weddingUuid },
    { query: { enabled: Boolean(weddingUuid) } },
  );

  const { mutate: deleteContract, isPending: isDeleting } =
    useContractsDelete();

  const contracts = contractsResponse?.data?.items ?? [];
  const totalCount = contractsResponse?.data?.count ?? 0;
  const summary = summaryResponse?.data;

  const paginationInfo = getPaginationInfo(
    pagination.page,
    pagination.pageSize,
    totalCount,
  );

  const invalidateContracts = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: getContractsListQueryKey() });
    queryClient.invalidateQueries({
      queryKey: getContractsSummaryGetQueryKey(),
    });
  }, [queryClient]);

  const handleConfirmDelete = useCallback(() => {
    if (!deletingContract) return;
    deleteContract(
      { uuid: deletingContract.uuid },
      createMutationCallbacks({
        successMsg: "Contrato excluído com sucesso!",
        fallbackErrorMsg: "Erro ao excluir contrato.",
        onSuccess: () => {
          setDeletingContract(null);
          invalidateContracts();
        },
      }),
    );
  }, [deleteContract, deletingContract, invalidateContracts]);

  return {
    contracts,
    totalCount,
    summary,
    isLoading,
    isFetching,
    error,
    refetch,
    pagination,
    paginationInfo,
    typeFilter,
    setTypeFilter: handleTypeChange,
    statusFilter,
    setStatusFilter: handleStatusChange,
    search,
    setSearch: handleSearchChange,
    detailContractUuid,
    setDetailContractUuid,
    uploadOpen,
    setUploadOpen,
    cancelingContract,
    setCancelingContract,
    deletingContract,
    setDeletingContract,
    isDeleting,
    handleConfirmDelete,
    invalidateContracts,
  };
}
