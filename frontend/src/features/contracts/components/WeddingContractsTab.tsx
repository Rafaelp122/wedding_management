import { lazy, Suspense, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  FileText,
  Plus,
  Search,
  Wallet,
} from "lucide-react";

import { getContractsDetailsReadQueryKey } from "@/api/generated/v1/endpoints/contracts/contracts";
import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import { getApiErrorInfo } from "@/api/error-utils";
import { formatCurrencyBR } from "@/lib/formatters";
import { DataPagination } from "@/components/data-pagination";
import {
  EmptySectionState,
  FilterChips,
  SectionCard,
  TabSummaryBar,
  type FilterChipOption,
  type TabSummaryItem,
} from "@/components/layouts";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ConfirmDeleteDialog } from "@/components/ui/confirm-delete-dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { invalidateWeddingFinanceQueries } from "@/features/finances/utils/invalidateFinanceQueries";
import {
  useWeddingContractsTab,
  WEDDING_CONTRACTS_PAGE_SIZE,
  type ContractStatusFilter,
  type ContractTypeFilter,
} from "../hooks/useWeddingContractsTab";
import { ContractsTable } from "./ContractsTable";
import { CancelContractDialog } from "./CancelContractDialog";

const ContractDetailDialog = lazy(() =>
  import("./ContractDetailDialog").then((m) => ({
    default: m.ContractDetailDialog,
  })),
);

const ContractUploadDialog = lazy(() =>
  import("./ContractUploadDialog").then((m) => ({
    default: m.ContractUploadDialog,
  })),
);

const CreateExpenseDialog = lazy(() =>
  import("@/features/finances/components/expenses/CreateExpenseDialog").then(
    (m) => ({
      default: m.CreateExpenseDialog,
    }),
  ),
);

interface WeddingContractsTabProps {
  weddingUuid: string;
  onNavigateToFinances?: (expenseUuid?: string) => void;
}

/**
 * Aba dedicada de Contratos do detalhe do casamento (Smart Container, ADR-024).
 * Reúne contratos de Fornecedores e Assessoria com paginação server-side (10/página).
 */
export function WeddingContractsTab({
  weddingUuid,
  onNavigateToFinances,
}: WeddingContractsTabProps) {
  const queryClient = useQueryClient();
  const [expenseContract, setExpenseContract] = useState<ContractOut | null>(
    null,
  );
  const {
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
    setTypeFilter,
    statusFilter,
    setStatusFilter,
    search,
    setSearch,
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
  } = useWeddingContractsTab(weddingUuid);

  const summaryItems: TabSummaryItem[] = useMemo(
    () => [
      {
        id: "total",
        label: "Contratos",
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
        label: "Valor Efetivo",
        value: `R$ ${formatCurrencyBR(Number(summary?.effective_total ?? 0))}`,
        subtitle:
          Number(summary?.pending_addendums_total ?? 0) > 0
            ? `+ R$ ${formatCurrencyBR(Number(summary?.pending_addendums_total))} em adit. pend.`
            : undefined,
        icon: Wallet,
      },
    ],
    [summary, totalCount],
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

  const statusChipOptions: FilterChipOption<ContractStatusFilter>[] = useMemo(
    () => [
      { value: "all", label: "Todos os status" },
      { value: "DRAFT", label: "Rascunho", count: summary?.draft },
      { value: "PENDING", label: "Pendente", count: summary?.pending },
      { value: "SIGNED", label: "Assinado", count: summary?.signed },
      { value: "CANCELED", label: "Cancelado", count: summary?.canceled },
    ],
    [summary],
  );

  if (error) {
    const { message } = getApiErrorInfo(
      error,
      "Não foi possível carregar os contratos deste evento.",
    );
    return (
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
          <span>{message}</span>
          <Button type="button" variant="outline" size="sm" onClick={() => refetch()}>
            Tentar novamente
          </Button>
        </AlertDescription>
      </Alert>
    );
  }

  const hasFilters =
    typeFilter !== "all" || statusFilter !== "all" || Boolean(search.trim());

  return (
    <div className="space-y-6">
      <TabSummaryBar
        items={summaryItems}
        actions={
          <Button
            type="button"
            size="sm"
            onClick={() => setUploadOpen(true)}
            className="gap-1.5 cursor-pointer col-span-2 sm:col-span-1"
          >
            <Plus className="size-4" />
            Novo Contrato
          </Button>
        }
      />

      <SectionCard
        icon={FileText}
        title="Contratos do Casamento"
        count={totalCount}
        description="Instrumentos de fornecedores e honorários da assessoria vinculados a este evento."
        subHeader={
          <div className="space-y-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <FilterChips
                options={typeChipOptions}
                value={typeFilter}
                onChange={setTypeFilter}
                ariaLabel="Filtrar contratos por tipo"
              />
              <div className="relative w-full sm:w-64">
                <Search
                  className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Buscar contrato ou fornecedor..."
                  className="pl-8 h-9 text-sm"
                  aria-label="Buscar contratos"
                />
              </div>
            </div>
            <FilterChips
              options={statusChipOptions}
              value={statusFilter}
              onChange={setStatusFilter}
              ariaLabel="Filtrar contratos por status"
            />
          </div>
        }
        footer={
          totalCount > WEDDING_CONTRACTS_PAGE_SIZE ? (
            <DataPagination
              compact
              from={paginationInfo.from}
              to={paginationInfo.to}
              totalCount={paginationInfo.totalCount}
              totalPages={paginationInfo.totalPages}
              currentPage={paginationInfo.page}
              hasPrevious={paginationInfo.hasPrevious}
              hasNext={paginationInfo.hasNext}
              isFetching={isFetching}
              onPrevious={pagination.previousPage}
              onNext={pagination.nextPage}
              onGoToPage={pagination.goToPage}
            />
          ) : null
        }
      >
        {isLoading ? (
          <div className="space-y-3">
            <Skeleton className="h-12 w-full rounded-md" />
            <Skeleton className="h-12 w-full rounded-md" />
            <Skeleton className="h-12 w-full rounded-md" />
          </div>
        ) : contracts.length === 0 ? (
          <EmptySectionState
            icon={FileText}
            title={
              hasFilters
                ? "Nenhum contrato encontrado"
                : "Nenhum contrato cadastrado ainda"
            }
            description={
              hasFilters
                ? "Tente ajustar os filtros de tipo, status ou busca."
                : "Adicione contratos de fornecedores ou acompanhe os honorários da assessoria aqui."
            }
            action={
              !hasFilters ? (
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setUploadOpen(true)}
                  className="gap-1.5"
                >
                  <Plus className="size-4" />
                  Novo Contrato
                </Button>
              ) : undefined
            }
          />
        ) : (
          <ContractsTable
            contracts={contracts}
            showWeddingColumn={false}
            onViewDetails={(c) => setDetailContractUuid(c.uuid)}
            onCancel={setCancelingContract}
            onDelete={setDeletingContract}
          />
        )}
      </SectionCard>

      {detailContractUuid ? (
        <Suspense fallback={null}>
          <ContractDetailDialog
            contractUuid={detailContractUuid}
            weddingUuid={weddingUuid}
            open={Boolean(detailContractUuid)}
            onOpenChange={(open) => {
              if (!open) setDetailContractUuid(null);
            }}
            onExpenseClick={(expenseUuid) => {
              setDetailContractUuid(null);
              onNavigateToFinances?.(expenseUuid ?? undefined);
            }}
            onGenerateExpense={(contract) => {
              setDetailContractUuid(null);
              setExpenseContract(contract);
            }}
          />
        </Suspense>
      ) : null}

      {expenseContract ? (
        <Suspense fallback={null}>
          <CreateExpenseDialog
            weddingUuid={weddingUuid}
            open={Boolean(expenseContract)}
            initialContract={expenseContract}
            onOpenChange={(open) => {
              if (!open) setExpenseContract(null);
            }}
            onSuccess={() => {
              const contractUuid = expenseContract.uuid;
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

      {uploadOpen ? (
        <Suspense fallback={null}>
          <ContractUploadDialog
            weddingUuid={weddingUuid}
            open={uploadOpen}
            onOpenChange={setUploadOpen}
            onSuccess={() => {
              setUploadOpen(false);
              invalidateContracts();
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
    </div>
  );
}
