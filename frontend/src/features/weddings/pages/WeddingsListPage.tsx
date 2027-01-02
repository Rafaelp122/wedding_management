import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { FileText, Heart, Plus } from "lucide-react";

import { useWeddingsPage } from "../hooks/useWeddingsPage";
import { WeddingsTable } from "../components/WeddingsTable";
import { CreateWeddingDialog } from "../components/CreateWeddingDialog";
import { CreateProposalDialog } from "../components/CreateProposalDialog";
import { EditWeddingDialog } from "../components/EditWeddingDialog";
import { DeleteWeddingDialog } from "../components/DeleteWeddingDialog";
import type { WeddingStatusFilter } from "../utils/wedding-status";
import {
  ListPageErrorState,
  ListPageLoadingState,
} from "@/components/page-states";
import { DataPagination } from "@/components/data-pagination";
import { getApiErrorInfo } from "@/api/error-utils";
import { getDashboardSummaryQueryKey } from "@/api/generated/v1/endpoints/dashboard/dashboard";
import { getSchedulerEventsListQueryKey } from "@/api/generated/v1/endpoints/scheduler/scheduler";
import { getWeddingsListQueryKey } from "@/api/generated/v1/endpoints/weddings/weddings";
import type { WeddingOut } from "@/api/generated/v1/models/weddingOut";
import { WeddingStatusEnum } from "@/api/generated/v1/models/weddingStatusEnum";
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

export default function WeddingsListPage() {
  const {
    search,
    setSearch,
    statusFilter,
    setStatusFilter,
    createDialogOpen,
    setCreateDialogOpen,
    filteredWeddings,
    totalCount,
    isLoading,
    isFetching,
    error,
    refetch,
    pagination,
  } = useWeddingsPage();

  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [proposalDialogOpen, setProposalDialogOpen] = useState(false);
  const [editingWedding, setEditingWedding] = useState<WeddingOut | null>(null);
  const [deletingWedding, setDeletingWedding] = useState<WeddingOut | null>(
    null,
  );

  const hasFilters = Boolean(search.trim()) || statusFilter !== "all";
  const errorMessage = error
    ? getApiErrorInfo(error, "Não foi possível carregar a lista de casamentos.")
        .message
    : null;

  return (
    <PageContainer>
      <PageHeader
        title="Casamentos"
        description="Gerencie e acompanhe os eventos da assessoria."
        actions={
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setProposalDialogOpen(true)}
              className="gap-2"
            >
              <FileText className="size-4" aria-hidden="true" />
              Nova Proposta
            </Button>
            <Button type="button" onClick={() => setCreateDialogOpen(true)}>
              <Plus className="mr-2 size-4" aria-hidden="true" />
              Novo Casamento
            </Button>
          </div>
        }
      />

      <PageFilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Buscar por noivos ou local..."
      >
        <Select
          value={statusFilter}
          onValueChange={(value) =>
            setStatusFilter(value as WeddingStatusFilter)
          }
        >
          <SelectTrigger
            aria-label="Filtrar por status"
            className="w-full sm:w-48"
          >
            <SelectValue placeholder="Todos os Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos os Status</SelectItem>
            <SelectItem value={WeddingStatusEnum.PROPOSAL}>Proposta</SelectItem>
            <SelectItem value={WeddingStatusEnum.PLANNING}>
              Planejamento
            </SelectItem>
            <SelectItem value={WeddingStatusEnum.IN_PROGRESS}>
              Em Andamento
            </SelectItem>
            <SelectItem value={WeddingStatusEnum.COMPLETED}>
              Concluído
            </SelectItem>
            <SelectItem value={WeddingStatusEnum.CANCELED}>
              Cancelado
            </SelectItem>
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
          ) : filteredWeddings.length === 0 ? (
            <div className="p-6">
              <EmptySectionState
                icon={Heart}
                title={
                  hasFilters
                    ? "Nenhum casamento encontrado"
                    : "Nenhum casamento cadastrado"
                }
                description={
                  hasFilters
                    ? "Tente ajustar os filtros de busca ou status."
                    : "Cadastre o primeiro casal para acompanhar checklist, cronograma, contratos e financeiro."
                }
                action={
                  !hasFilters ? (
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => setCreateDialogOpen(true)}
                      className="gap-1.5"
                    >
                      <Plus className="size-4" aria-hidden="true" />
                      Novo Casamento
                    </Button>
                  ) : undefined
                }
              />
            </div>
          ) : (
            <>
              <WeddingsTable
                weddings={filteredWeddings}
                onWeddingClick={(wedding) =>
                  navigate(`/weddings/${wedding.uuid}`)
                }
                onEditClick={(wedding) => setEditingWedding(wedding)}
                onDeleteClick={(wedding) => setDeletingWedding(wedding)}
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

      <CreateWeddingDialog
        open={createDialogOpen}
        onOpenChange={setCreateDialogOpen}
        onSuccess={() => {
          refetch();
          queryClient.invalidateQueries({
            queryKey: getDashboardSummaryQueryKey(),
          });
          setCreateDialogOpen(false);
        }}
      />

      <CreateProposalDialog
        open={proposalDialogOpen}
        onOpenChange={setProposalDialogOpen}
        onSuccess={() => {
          refetch();
          queryClient.invalidateQueries({
            queryKey: getDashboardSummaryQueryKey(),
          });
          queryClient.invalidateQueries({
            queryKey: getWeddingsListQueryKey(),
          });
          setProposalDialogOpen(false);
        }}
      />

      {editingWedding && (
        <EditWeddingDialog
          key={editingWedding.uuid}
          wedding={editingWedding}
          open={!!editingWedding}
          onOpenChange={(open) => !open && setEditingWedding(null)}
          onSuccess={() => {
            refetch();
            setEditingWedding(null);
          }}
        />
      )}

      {deletingWedding && (
        <DeleteWeddingDialog
          key={deletingWedding.uuid}
          wedding={deletingWedding}
          open={!!deletingWedding}
          onOpenChange={(open) => !open && setDeletingWedding(null)}
          onSuccess={() => {
            refetch();
            queryClient.invalidateQueries({
              queryKey: getDashboardSummaryQueryKey(),
            });
            queryClient.invalidateQueries({
              queryKey: getWeddingsListQueryKey(),
            });
            queryClient.invalidateQueries({
              queryKey: getSchedulerEventsListQueryKey(),
            });
            setDeletingWedding(null);
          }}
        />
      )}
    </PageContainer>
  );
}
