import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, FileText, Search, Wallet } from "lucide-react";

import {
  getContractsDetailsReadQueryKey,
  getContractsListQueryKey,
  getContractsSummaryGetQueryKey,
  useContractsDelete,
  useContractsList,
  useContractsSummaryGet,
} from "@/api/generated/v1/endpoints/contracts/contracts";
import { useSuppliersList } from "@/api/generated/v1/endpoints/suppliers/suppliers";
import { getApiErrorInfo } from "@/api/error-utils";
import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import { formatCurrencyBR } from "@/lib/formatters";
import {
  ListPageErrorState,
  ListPageLoadingState,
} from "@/components/page-states";
import { DataPagination } from "@/components/data-pagination";
import {
  EmptySectionState,
  FilterChips,
  PageContainer,
  PageHeader,
  SectionCard,
  TabSummaryBar,
  type FilterChipOption,
  type TabSummaryItem,
} from "@/components/layouts";
import { ConfirmDeleteDialog } from "@/components/ui/confirm-delete-dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { CONTRACT_STATUS_OPTIONS } from "@/features/contracts/constants";
import { invalidateWeddingFinanceQueries } from "@/features/finances/utils/invalidateFinanceQueries";
import { useDebounce } from "@/hooks/use-debounce";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";
import { ContractsTable } from "../components/ContractsTable";
import { ContractDetailDialog } from "../components/ContractDetailDialog";
import { CancelContractDialog } from "../components/CancelContractDialog";

const CreateExpenseDialog = lazy(() =>
  import("@/features/finances/components/expenses/CreateExpenseDialog").then(
    (m) => ({
      default: m.CreateExpenseDialog,
    }),
  ),
);

export const CONTRACTS_PAGE_SIZE = 10;

type ContractTypeFilter = "all" | "SUPPLIER" | "PLANNER";

export default function ContractsGlobalPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const initialSupplierId = searchParams.get("supplier_id") ?? "all";

  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 300);
  const [typeFilter, setTypeFilter] = useState<ContractTypeFilter>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [supplierFilter, setSupplierFilter] = useState<string>(initialSupplierId);
  const [selectedContract, setSelectedContract] = useState<ContractOut | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [cancelingContract, setCancelingContract] = useState<ContractOut | null>(
    null,
  );
  const [deletingContract, setDeletingContract] = useState<ContractOut | null>(
    null,
  );
  const [expenseContract, setExpenseContract] = useState<ContractOut | null>(
    null,
  );

  const pagination = usePagination(CONTRACTS_PAGE_SIZE);
  const { resetPage } = pagination;

  useEffect(() => {
    const supplierParam = searchParams.get("supplier_id");
    if (supplierParam) {
      setSupplierFilter(supplierParam);
      resetPage();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  useEffect(() => {
    resetPage();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  const handleTypeChange = useCallback(
    (value: ContractTypeFilter) => {
      setTypeFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleStatusChange = useCallback(
    (value: string) => {
      setStatusFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const handleSupplierChange = useCallback(
    (value: string) => {
      setSupplierFilter(value);
      resetPage();
    },
    [resetPage],
  );

  const contractsParams = useMemo(
    () => ({
      limit: pagination.limit,
      offset: pagination.offset,
      ...(statusFilter !== "all" ? { status: statusFilter } : {}),
      ...(typeFilter !== "all" ? { contract_type: typeFilter } : {}),
      ...(supplierFilter !== "all" ? { supplier_id: supplierFilter } : {}),
      ...(debouncedSearch.trim() ? { search: debouncedSearch.trim() } : {}),
    }),
    [
      pagination.limit,
      pagination.offset,
      statusFilter,
      typeFilter,
      supplierFilter,
      debouncedSearch,
    ],
  );

  // Mantém apenas supplier_id no resumo para preservar as contagens dos chips de tipo.
  const summaryParams = useMemo(
    () => (supplierFilter !== "all" ? { supplier_id: supplierFilter } : undefined),
    [supplierFilter],
  );

  const {
    data: contractsResponse,
    isLoading: isLoadingContracts,
    isFetching: isFetchingContracts,
    error: contractsError,
    refetch,
  } = useContractsList(contractsParams, {
    query: {
      placeholderData: (previousData) => previousData,
    },
  });

  const { data: summaryResponse } = useContractsSummaryGet(summaryParams);
  const summary = summaryResponse?.data;

  const { data: suppliersResponse } = useSuppliersList({ limit: 100 });
  const suppliers = suppliersResponse?.data?.items ?? [];

  const { mutate: deleteContract, isPending: isDeleting } =
    useContractsDelete();

  const contracts = contractsResponse?.data?.items ?? [];
  const totalCount = contractsResponse?.data?.count ?? 0;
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

  const typeChipOptions: FilterChipOption<ContractTypeFilter>[] = useMemo(
    () => [
      { value: "all", label: "Todos", count: summary?.total },
      {
        value: "SUPPLIER",
        label: "Fornecedores",
        count: summary?.supplier_count,
      },
      {
        value: "PLANNER",
        label: "Assessoria",
        count: summary?.planner_count,
      },
    ],
    [summary],
  );

  const summaryItems: TabSummaryItem[] = useMemo(
    () => [
      {
        id: "total",
        label: "Total de Contratos",
        value: summary?.total ?? totalCount,
        icon: FileText,
      },
      {
        id: "signed",
        label: "Assinados",
        value: summary?.signed ?? 0,
        icon: CheckCircle2,
      },
      {
        id: "pending",
        label: "Pendentes",
        value: summary?.pending ?? 0,
        tone: (summary?.pending ?? 0) > 0 ? "warning" : "default",
        icon: Clock,
      },
      {
        id: "effective",
        label: "Valor Efetivo Ativo",
        value: `R$ ${formatCurrencyBR(Number(summary?.effective_total ?? 0))}`,
        subtitle:
          (summary?.expiring_soon ?? 0) > 0
            ? `${summary?.expiring_soon} vencendo em 30d`
            : undefined,
        icon: Wallet,
      },
    ],
    [summary, totalCount],
  );

  const handleOpenDetail = (contract: ContractOut) => {
    setSelectedContract(contract);
    setDetailOpen(true);
  };

  const hasFilters =
    typeFilter !== "all" ||
    statusFilter !== "all" ||
    supplierFilter !== "all" ||
    Boolean(debouncedSearch.trim() || search.trim());

  const errorMessage = contractsError
    ? getApiErrorInfo(
        contractsError,
        "Não foi possível carregar os contratos.",
      ).message
    : null;

  return (
    <PageContainer>
      <PageHeader
        title="Contratos"
        description="Acompanhe contratos e termos aditivos de todos os casamentos da assessoria."
      />

      <TabSummaryBar items={summaryItems} />

      <SectionCard
        icon={FileText}
        title="Carteira de Contratos"
        count={totalCount}
        subHeader={
          <div className="space-y-3">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <FilterChips
                options={typeChipOptions}
                value={typeFilter}
                onChange={handleTypeChange}
                ariaLabel="Filtrar contratos por tipo"
              />
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                <div className="relative w-full sm:w-64">
                  <Search
                    className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <Input
                    type="search"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Buscar por contrato, fornecedor ou casamento..."
                    aria-label="Buscar por contrato, fornecedor ou casamento"
                    className="pl-8 h-9 text-sm"
                  />
                </div>

                <Select value={statusFilter} onValueChange={handleStatusChange}>
                  <SelectTrigger
                    className="w-full sm:w-44 h-9"
                    aria-label="Filtrar por status"
                  >
                    <SelectValue placeholder="Status" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Todos os status</SelectItem>
                    {CONTRACT_STATUS_OPTIONS.map((opt) => (
                      <SelectItem key={opt.value} value={opt.value}>
                        {opt.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>

                <Select
                  value={supplierFilter}
                  onValueChange={handleSupplierChange}
                >
                  <SelectTrigger
                    className="w-full sm:w-52 h-9"
                    aria-label="Filtrar por fornecedor"
                  >
                    <SelectValue placeholder="Fornecedor" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Todos os fornecedores</SelectItem>
                    {suppliers.map((s) => (
                      <SelectItem key={s.uuid} value={s.uuid}>
                        {s.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
          </div>
        }
        footer={
          !errorMessage && totalCount > CONTRACTS_PAGE_SIZE ? (
            <DataPagination
              compact
              from={paginationInfo.from}
              to={paginationInfo.to}
              totalCount={paginationInfo.totalCount}
              totalPages={paginationInfo.totalPages}
              currentPage={paginationInfo.page}
              hasPrevious={paginationInfo.hasPrevious}
              hasNext={paginationInfo.hasNext}
              isFetching={isFetchingContracts}
              onPrevious={pagination.previousPage}
              onNext={pagination.nextPage}
              onGoToPage={pagination.goToPage}
            />
          ) : null
        }
      >
        {errorMessage ? (
          <ListPageErrorState message={errorMessage} onRetry={refetch} />
        ) : isLoadingContracts ? (
          <ListPageLoadingState withHeader={false} />
        ) : contracts.length === 0 ? (
          <EmptySectionState
            icon={FileText}
            title={
              hasFilters
                ? "Nenhum contrato encontrado"
                : "Nenhum contrato cadastrado"
            }
            description={
              hasFilters
                ? "Tente ajustar os filtros de busca, tipo, status ou fornecedor."
                : "Os contratos cadastrados dentro de cada casamento aparecerão consolidados aqui."
            }
          />
        ) : (
          <ContractsTable
            contracts={contracts}
            showWeddingColumn={true}
            onViewDetails={handleOpenDetail}
            onCancel={setCancelingContract}
            onDelete={setDeletingContract}
          />
        )}
      </SectionCard>

      {selectedContract && detailOpen ? (
        <ContractDetailDialog
          contractUuid={selectedContract.uuid}
          weddingUuid={selectedContract.wedding}
          open={detailOpen}
          onOpenChange={(open) => {
            setDetailOpen(open);
            if (!open) {
              setSelectedContract(null);
            }
          }}
          onExpenseClick={(expenseUuid) => {
            const weddingUuid = selectedContract.wedding;
            setDetailOpen(false);
            setSelectedContract(null);
            navigate(
              expenseUuid
                ? `/weddings/${weddingUuid}?tab=finances&expense_id=${expenseUuid}`
                : `/weddings/${weddingUuid}?tab=finances`,
            );
          }}
          onGenerateExpense={(contract) => {
            setDetailOpen(false);
            setSelectedContract(null);
            setExpenseContract(contract);
          }}
        />
      ) : null}

      {expenseContract ? (
        <Suspense fallback={null}>
          <CreateExpenseDialog
            weddingUuid={expenseContract.wedding}
            open={Boolean(expenseContract)}
            initialContract={expenseContract}
            onOpenChange={(open) => {
              if (!open) setExpenseContract(null);
            }}
            onSuccess={() => {
              const { uuid: contractUuid, wedding: weddingUuid } =
                expenseContract;
              setExpenseContract(null);
              invalidateContracts();
              queryClient.invalidateQueries({
                queryKey: getContractsDetailsReadQueryKey(contractUuid),
              });
              invalidateWeddingFinanceQueries(queryClient, weddingUuid);
            }}
          />
        </Suspense>
      ) : null}

      {cancelingContract ? (
        <CancelContractDialog
          contract={cancelingContract}
          open={Boolean(cancelingContract)}
          onOpenChange={(open) => {
            if (!open) setCancelingContract(null);
          }}
          onSuccess={() => {
            setCancelingContract(null);
            invalidateContracts();
          }}
        />
      ) : null}

      <ConfirmDeleteDialog
        open={Boolean(deletingContract)}
        onOpenChange={(open) => {
          if (!open) setDeletingContract(null);
        }}
        title="Excluir Contrato"
        description="Esta ação removerá permanentemente o contrato e seus vínculos."
        itemName={
          deletingContract?.name ||
          deletingContract?.supplier_name ||
          deletingContract?.description ||
          ""
        }
        consequences={[
          "Itens logísticos serão desvinculados",
          "Despesas vinculadas perderão a referência ao contrato",
          "Parcelas já pagas serão preservadas na despesa",
        ]}
        onConfirm={handleConfirmDelete}
        isPending={isDeleting}
      />
    </PageContainer>
  );
}
