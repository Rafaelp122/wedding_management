import { useCallback, useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus, Users } from "lucide-react";

import {
  useListClients,
  useDeleteClient,
  getListClientsQueryKey,
} from "@/api/generated/v1/endpoints/clients/clients";
import { getApiErrorInfo } from "@/api/error-utils";
import type { ClientOut } from "@/api/generated/v1/models/clientOut";
import { useDebounce } from "@/hooks/use-debounce";
import { getPaginationInfo, usePagination } from "@/hooks/use-pagination";

import { ClientsTable } from "../components/ClientsTable";
import { CreateClientDialog } from "../components/CreateClientDialog";
import { ConfirmDeleteDialog } from "@/components/ui/confirm-delete-dialog";
import { DataPagination } from "@/components/data-pagination";
import {
  ListPageErrorState,
  ListPageLoadingState,
} from "@/components/page-states";
import {
  EmptySectionState,
  PageCardContainer,
  PageContainer,
  PageFilterBar,
  PageHeader,
} from "@/components/layouts";
import { Button } from "@/components/ui/button";

export const CLIENTS_PAGE_SIZE = 10;

/**
 * Smart Component para a página de listagem geral de clientes (ADR-024).
 */
export default function ClientsListPage() {
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 300);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [selectedClient, setSelectedClient] = useState<ClientOut | null>(null);
  const [clientToDelete, setClientToDelete] = useState<ClientOut | null>(null);

  const queryClient = useQueryClient();
  const pagination = usePagination(CLIENTS_PAGE_SIZE);
  const { resetPage } = pagination;

  useEffect(() => {
    resetPage();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  const {
    data: clientsData,
    isLoading,
    isFetching,
    error,
    refetch,
  } = useListClients(
    {
      q: debouncedSearch.trim() || undefined,
      limit: pagination.limit,
      offset: pagination.offset,
    },
    {
      query: {
        placeholderData: (previousData) => previousData,
      },
    },
  );

  const deleteMutation = useDeleteClient({
    mutation: {
      onSuccess: () => {
        toast.success("Cliente removido com sucesso.");
        queryClient.invalidateQueries({ queryKey: getListClientsQueryKey() });
        setClientToDelete(null);
      },
      onError: (err: unknown) => {
        const { message } = getApiErrorInfo(
          err,
          "Erro ao excluir cliente. Verifique se ele possui vínculos.",
        );
        toast.error(message);
      },
    },
  });

  const clients = useMemo(() => clientsData?.data?.items ?? [], [clientsData]);
  const totalCount = clientsData?.data?.count ?? 0;
  const paginationInfo = getPaginationInfo(
    pagination.page,
    pagination.pageSize,
    totalCount,
  );
  const hasFilters = Boolean(debouncedSearch.trim() || search.trim());

  const handleOpenCreate = useCallback(() => {
    setSelectedClient(null);
    setDialogOpen(true);
  }, []);

  const handleOpenEdit = useCallback((client: ClientOut) => {
    setSelectedClient(client);
    setDialogOpen(true);
  }, []);

  const handleConfirmDelete = () => {
    if (!clientToDelete) return;
    deleteMutation.mutate({ uuid: clientToDelete.uuid });
  };

  const errorMessage = error
    ? getApiErrorInfo(
        error,
        "Não foi possível carregar a lista de clientes da assessoria.",
      ).message
    : null;

  return (
    <PageContainer>
      <PageHeader
        title="Clientes"
        description="Gerencie noivos e contratantes vinculados à assessoria."
        actions={
          <Button type="button" onClick={handleOpenCreate} className="gap-2 shrink-0">
            <Plus className="size-4" aria-hidden="true" />
            Novo Cliente
          </Button>
        }
      />

      <PageFilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Buscar por nome, CPF ou e-mail..."
      />

      {errorMessage ? (
        <ListPageErrorState message={errorMessage} onRetry={refetch} />
      ) : (
        <PageCardContainer>
          {isLoading ? (
            <div className="p-6">
              <ListPageLoadingState withHeader={false} />
            </div>
          ) : clients.length === 0 ? (
            <div className="p-6">
              <EmptySectionState
                icon={Users}
                title={
                  hasFilters
                    ? "Nenhum cliente encontrado"
                    : "Nenhum cliente cadastrado"
                }
                description={
                  hasFilters
                    ? "Tente ajustar os termos de busca."
                    : "Cadastre noivos e contratantes para vincular aos casamentos da assessoria."
                }
                action={
                  !hasFilters ? (
                    <Button
                      type="button"
                      size="sm"
                      onClick={handleOpenCreate}
                      className="gap-1.5"
                    >
                      <Plus className="size-4" aria-hidden="true" />
                      Novo Cliente
                    </Button>
                  ) : undefined
                }
              />
            </div>
          ) : (
            <>
              <ClientsTable
                clients={clients}
                onEditClient={handleOpenEdit}
                onDeleteClient={(client) => setClientToDelete(client)}
                deletingClientUuid={
                  deleteMutation.isPending ? clientToDelete?.uuid ?? null : null
                }
              />
              <DataPagination
                from={paginationInfo.from}
                to={paginationInfo.to}
                totalCount={totalCount}
                totalPages={paginationInfo.totalPages}
                currentPage={paginationInfo.page}
                hasPrevious={paginationInfo.hasPrevious}
                hasNext={paginationInfo.hasNext}
                isFetching={isFetching}
                onPrevious={pagination.previousPage}
                onNext={pagination.nextPage}
                onGoToPage={pagination.goToPage}
              />
            </>
          )}
        </PageCardContainer>
      )}

      <CreateClientDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        client={selectedClient}
      />

      <ConfirmDeleteDialog
        open={Boolean(clientToDelete)}
        onOpenChange={(open) => !open && setClientToDelete(null)}
        title="Excluir Cliente"
        description="Esta ação removerá o cliente permanentemente."
        itemName={clientToDelete?.name ?? ""}
        onConfirm={handleConfirmDelete}
        isPending={deleteMutation.isPending}
      />
    </PageContainer>
  );
}
