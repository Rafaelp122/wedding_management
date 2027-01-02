import { lazy, Suspense, useState } from "react";
import { Building2, Plus } from "lucide-react";

import { getApiErrorInfo } from "@/api/error-utils";
import {
  ListPageErrorState,
  ListPageLoadingState,
} from "@/components/page-states";
import { SupplierFormDialog } from "../components/SupplierFormDialog";
import { SuppliersTable } from "../components/SuppliersTable";
import { ConfirmDeleteDialog } from "@/components/ui/confirm-delete-dialog";
import { DataPagination } from "@/components/data-pagination";
import { useSuppliersPage } from "../hooks/useSuppliersPage";
import type { SupplierStatusFilter } from "../types";
import {
  EmptySectionState,
  PageCardContainer,
  PageContainer,
  PageFilterBar,
  PageHeader,
} from "@/components/layouts";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const SupplierDetailDialog = lazy(
  () =>
    import("../components/SupplierDetailDialog").then((m) => ({
      default: m.SupplierDetailDialog,
    })),
);

export default function SuppliersPage() {
  const [detailUuid, setDetailUuid] = useState<string | null>(null);

  const {
    search,
    setSearch,
    statusFilter,
    setStatusFilter,
    formOpen,
    setFormOpen,
    formMode,
    editingSupplier,
    supplierToDelete,
    setSupplierToDelete,
    filteredSuppliers,
    totalCount,
    isLoading,
    isFetching,
    error,
    refetch,
    isDeleting,
    openCreateDialog,
    openEditDialog,
    handleDeleteSupplier,
    pagination,
  } = useSuppliersPage();

  const hasFilters = Boolean(search.trim()) || statusFilter !== "all";
  const errorMessage = error
    ? getApiErrorInfo(
        error,
        "Não foi possível carregar a lista de fornecedores.",
      ).message
    : null;

  return (
    <PageContainer>
      <PageHeader
        title="Fornecedores"
        description="Gerencie o cadastro global de fornecedores da sua assessoria."
        actions={
          <Button type="button" onClick={openCreateDialog}>
            <Plus className="mr-2 size-4" aria-hidden="true" />
            Novo Fornecedor
          </Button>
        }
      />

      <PageFilterBar
        search={search}
        onSearchChange={(value) => setSearch(value)}
        searchPlaceholder="Buscar por nome, e-mail, telefone ou CNPJ..."
      >
        <Select
          value={statusFilter}
          onValueChange={(value: SupplierStatusFilter) => setStatusFilter(value)}
        >
          <SelectTrigger className="w-full sm:w-50" aria-label="Filtrar por status">
            <SelectValue placeholder="Filtrar por status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos os status</SelectItem>
            <SelectItem value="active">Ativos</SelectItem>
            <SelectItem value="inactive">Inativos</SelectItem>
          </SelectContent>
        </Select>
      </PageFilterBar>

      {errorMessage ? (
        <ListPageErrorState message={errorMessage} onRetry={refetch} />
      ) : (
        <PageCardContainer>
          {isLoading ? (
            <div className="p-6">
              <ListPageLoadingState withHeader={false} />
            </div>
          ) : filteredSuppliers.length === 0 ? (
            <div className="p-6">
              <EmptySectionState
                icon={Building2}
                title={
                  hasFilters
                    ? "Nenhum fornecedor encontrado"
                    : "Nenhum fornecedor cadastrado"
                }
                description={
                  hasFilters
                    ? "Tente ajustar os filtros de busca ou status."
                    : "Cadastre os fornecedores parceiros para vinculá-los a contratos e despesas."
                }
                action={
                  !hasFilters ? (
                    <Button
                      type="button"
                      size="sm"
                      onClick={openCreateDialog}
                      className="gap-1.5"
                    >
                      <Plus className="size-4" aria-hidden="true" />
                      Novo Fornecedor
                    </Button>
                  ) : undefined
                }
              />
            </div>
          ) : (
            <>
              <SuppliersTable
                suppliers={filteredSuppliers}
                onEdit={openEditDialog}
                onDelete={setSupplierToDelete}
                onDetail={setDetailUuid}
              />
              <DataPagination
                from={pagination.info.from}
                to={pagination.info.to}
                totalCount={totalCount}
                totalPages={pagination.info.totalPages}
                currentPage={pagination.info.page}
                hasPrevious={pagination.info.hasPrevious}
                hasNext={pagination.info.hasNext}
                isFetching={isFetching}
                onPrevious={pagination.previousPage}
                onNext={pagination.nextPage}
                onGoToPage={pagination.goToPage}
              />
            </>
          )}
        </PageCardContainer>
      )}

      <SupplierFormDialog
        open={formOpen}
        onOpenChange={setFormOpen}
        mode={formMode}
        supplier={editingSupplier}
        onSuccess={() => refetch()}
      />

      <ConfirmDeleteDialog
        open={!!supplierToDelete}
        onOpenChange={(open) => {
          if (!open) setSupplierToDelete(null);
        }}
        title="Excluir fornecedor"
        description="Esta ação não pode ser desfeita."
        itemName={supplierToDelete?.name || ""}
        onConfirm={handleDeleteSupplier}
        isPending={isDeleting}
      />

      <Suspense fallback={null}>
        <SupplierDetailDialog
          supplierUuid={detailUuid}
          open={!!detailUuid}
          onOpenChange={(open) => {
            if (!open) setDetailUuid(null);
          }}
        />
      </Suspense>
    </PageContainer>
  );
}
