import { useState, useMemo, useCallback } from "react";
import { CheckCircle2, Clock, FileText, Wallet } from "lucide-react";

import {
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
  PageFilterBar,
  PageHeader,
  SectionCard,
  TabSummaryBar,
  type FilterChipOption,
  type TabSummaryItem,
} from "@/components/layouts";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { CONTRACT_STATUS_OPTIONS } from "@/features/contracts/constants";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";
import { ContractsTable } from "../components/ContractsTable";
import { ContractDetailDialog } from "../components/ContractDetailDialog";

export const CONTRACTS_PAGE_SIZE = 10;

type ContractTypeFilter = "all" | "SUPPLIER" | "PLANNER";

export default function ContractsGlobalPage() {
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<ContractTypeFilter>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [supplierFilter, setSupplierFilter] = useState<string>("all");
  const [selectedContract, setSelectedContract] = useState<ContractOut | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);

  const pagination = usePagination(CONTRACTS_PAGE_SIZE);
  const { resetPage } = pagination;

  const handleSearchChange = useCallback(
    (value: string) => {
      setSearch(value);
      resetPage();
    },
    [resetPage],
  );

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
      ...(search.trim() ? { search: search.trim() } : {}),
    }),
    [pagination.limit, pagination.offset, statusFilter, typeFilter, supplierFilter, search],
  );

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
  } = useContractsList(contractsParams);

  const { data: summaryResponse } = useContractsSummaryGet(summaryParams);
  const summary = summaryResponse?.data;

  const { data: suppliersResponse } = useSuppliersList();
  const suppliers = suppliersResponse?.data?.items ?? [];

  const contracts = contractsResponse?.data?.items ?? [];
  const totalCount = contractsResponse?.data?.count ?? 0;
  const paginationInfo = getPaginationInfo(
    pagination.page,
    pagination.pageSize,
    totalCount,
  );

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
        label: "Formalizados / Assinados",
        value: summary?.signed ?? 0,
        icon: CheckCircle2,
      },
      {
        id: "pending",
        label: "Pendentes de Assinatura",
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

  if (contractsError) {
    const { message } = getApiErrorInfo(
      contractsError,
      "Não foi possível carregar os contratos.",
    );
    return <ListPageErrorState message={message} onRetry={refetch} />;
  }

  return (
    <PageContainer>
      <PageHeader
        title="Contratos"
        description="Gestão centralizada de todos os contratos e termos aditivos da assessoria."
      />

      <TabSummaryBar items={summaryItems} />

      <PageFilterBar
        search={search}
        onSearchChange={handleSearchChange}
        searchPlaceholder="Buscar por contrato, fornecedor ou casamento..."
      >
        <Select value={statusFilter} onValueChange={handleStatusChange}>
          <SelectTrigger className="w-full sm:w-44" aria-label="Filtrar por status">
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

        <Select value={supplierFilter} onValueChange={handleSupplierChange}>
          <SelectTrigger className="w-full sm:w-52" aria-label="Filtrar por fornecedor">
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
      </PageFilterBar>

      <SectionCard
        icon={FileText}
        title="Carteira de Contratos"
        count={totalCount}
        subHeader={
          <FilterChips
            options={typeChipOptions}
            value={typeFilter}
            onChange={handleTypeChange}
            ariaLabel="Filtrar contratos por tipo"
          />
        }
        footer={
          totalCount > CONTRACTS_PAGE_SIZE ? (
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
        {isLoadingContracts ? (
          <ListPageLoadingState />
        ) : contracts.length === 0 ? (
          <EmptySectionState
            icon={FileText}
            title="Nenhum contrato encontrado"
            description="Tente ajustar os filtros de busca, tipo ou status."
          />
        ) : (
          <ContractsTable
            contracts={contracts}
            showWeddingColumn={true}
            onViewDetails={handleOpenDetail}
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
        />
      ) : null}
    </PageContainer>
  );
}
