import { lazy, Suspense, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardList,
  Package,
  Plus,
  Search,
  Truck,
} from "lucide-react";

import { useLogisticsItemsUpdate } from "@/api/generated/v1/endpoints/logistics/logistics";
import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import { getApiErrorInfo } from "@/api/error-utils";
import { invalidateWeddingFinanceQueries } from "@/features/finances/utils/invalidateFinanceQueries";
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  ACQUISITION_STATUS_OPTIONS,
  DELIVERY_STATUS_OPTIONS,
  PROCUREMENT_STATUS_OPTIONS,
} from "../constants";
import {
  useWeddingLogisticsTab,
  WEDDING_LOGISTICS_PAGE_SIZE,
  type ScopeFilter,
} from "../hooks/useWeddingLogisticsTab";
import { CreateItemDialog } from "./items/CreateItemDialog";
import { EditItemDialog } from "./items/EditItemDialog";
import { SupplyItemsTableView } from "./SupplyItemsTableView";

const CreateExpenseDialog = lazy(() =>
  import("@/features/finances/components/expenses/CreateExpenseDialog").then(
    (m) => ({
      default: m.CreateExpenseDialog,
    }),
  ),
);

interface WeddingLogisticsTabProps {
  weddingUuid: string;
}

/**
 * Aba dedicada de Logística do detalhe do casamento (Smart Container, ADR-024).
 * Foco exclusivo em SupplyItem (escopo, cotação, aquisição e entrega) com 10 itens/página.
 */
export function WeddingLogisticsTab({ weddingUuid }: WeddingLogisticsTabProps) {
  const queryClient = useQueryClient();
  const { mutateAsync: updateItem } = useLogisticsItemsUpdate();
  const [rejectionReason, setRejectionReason] = useState("");
  const [expenseItem, setExpenseItem] = useState<ItemOut | null>(null);
  const {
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
    setScopeFilter,
    procurementFilter,
    setProcurementFilter,
    acquisitionFilter,
    setAcquisitionFilter,
    deliveryFilter,
    setDeliveryFilter,
    search,
    setSearch,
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
  } = useWeddingLogisticsTab(weddingUuid);

  const summaryItems: TabSummaryItem[] = useMemo(
    () => [
      {
        id: "total",
        label: "Itens",
        value: summary?.total ?? totalCount,
        icon: Package,
      },
      {
        id: "included",
        label: "Incluídos",
        value: summary?.scope_included ?? 0,
        icon: CheckCircle2,
      },
      {
        id: "a_cotar",
        label: "A Cotar",
        value: summary?.procurement_a_cotar ?? 0,
        tone: (summary?.procurement_a_cotar ?? 0) > 0 ? "warning" : "default",
        icon: ClipboardList,
      },
      {
        id: "delivered",
        label: "Entregues",
        value: summary?.delivery_delivered ?? 0,
        icon: Truck,
      },
    ],
    [summary, totalCount],
  );

  const scopeChipOptions: FilterChipOption<ScopeFilter>[] = useMemo(
    () => [
      { value: "all", label: "Todos", count: summary?.total },
      { value: "INCLUDED", label: "Incluídos", count: summary?.scope_included },
      { value: "DESIRED", label: "Desejados", count: summary?.scope_desired },
      {
        value: "DISCARDED",
        label: "Descartados",
        count: summary?.scope_discarded,
      },
    ],
    [summary],
  );

  if (error) {
    const { message } = getApiErrorInfo(
      error,
      "Não foi possível carregar os itens logísticos deste evento.",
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
    scopeFilter !== "all" ||
    procurementFilter !== "all" ||
    acquisitionFilter !== "all" ||
    deliveryFilter !== "all" ||
    Boolean(search.trim());

  return (
    <div className="space-y-6">
      <TabSummaryBar
        items={summaryItems}
        actions={
          <Button
            type="button"
            size="sm"
            onClick={() => setCreateOpen(true)}
            className="gap-1.5 cursor-pointer col-span-2 sm:col-span-1"
          >
            <Plus className="size-4" />
            Novo Item
          </Button>
        }
      />

      <SectionCard
        icon={Package}
        title="Itens Logísticos"
        count={totalCount}
        description="Acompanhamento de escopo, cotação, aquisição e entrega física dos materiais."
        subHeader={
          <div className="space-y-3">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <FilterChips
                options={scopeChipOptions}
                value={scopeFilter}
                onChange={setScopeFilter}
                ariaLabel="Filtrar itens por escopo"
              />
              <div className="relative w-full lg:w-64">
                <Search
                  className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Buscar por nome ou descrição..."
                  className="pl-8 h-9 text-sm"
                  aria-label="Buscar itens logísticos"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <Select
                value={procurementFilter}
                onValueChange={setProcurementFilter}
              >
                <SelectTrigger className="h-9 text-xs" aria-label="Filtrar por cotação">
                  <SelectValue placeholder="Cotação" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Todas as cotações</SelectItem>
                  {PROCUREMENT_STATUS_OPTIONS.map((opt) => (
                    <SelectItem key={opt.value} value={opt.value}>
                      {opt.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Select
                value={acquisitionFilter}
                onValueChange={setAcquisitionFilter}
              >
                <SelectTrigger className="h-9 text-xs" aria-label="Filtrar por aquisição">
                  <SelectValue placeholder="Aquisição" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Todas as aquisições</SelectItem>
                  {ACQUISITION_STATUS_OPTIONS.map((opt) => (
                    <SelectItem key={opt.value} value={opt.value}>
                      {opt.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Select value={deliveryFilter} onValueChange={setDeliveryFilter}>
                <SelectTrigger className="h-9 text-xs" aria-label="Filtrar por entrega">
                  <SelectValue placeholder="Entrega" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Todas as entregas</SelectItem>
                  {DELIVERY_STATUS_OPTIONS.map((opt) => (
                    <SelectItem key={opt.value} value={opt.value}>
                      {opt.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
        }
        footer={
          totalCount > WEDDING_LOGISTICS_PAGE_SIZE ? (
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
        ) : items.length === 0 ? (
          <EmptySectionState
            icon={Package}
            title={
              hasFilters
                ? "Nenhum item encontrado"
                : "Nenhum item logístico planejado"
            }
            description={
              hasFilters
                ? "Tente ajustar os filtros de escopo, cotação, aquisição ou busca."
                : "Adicione materiais, equipamentos e itens para acompanhar escopo, cotação e entrega."
            }
            action={
              !hasFilters ? (
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setCreateOpen(true)}
                  className="gap-1.5"
                >
                  <Plus className="size-4" />
                  Novo Item
                </Button>
              ) : undefined
            }
          />
        ) : (
          <SupplyItemsTableView
            items={items}
            onEdit={setEditItem}
            onDelete={setDeletingItem}
            onDiscard={(item) => {
              setRejectionReason("");
              setDiscardItemTarget(item);
            }}
            onInclude={handleInclude}
            onStart={handleStart}
            onComplete={handleComplete}
            onReopen={handleReopen}
            onRevertToPending={handleRevertToPending}
            onDeliver={handleDeliver}
            onReturn={handleReturn}
            onTransitionProcurement={handleTransitionProcurement}
            onCreateExpense={setExpenseItem}
          />
        )}
      </SectionCard>

      {createOpen ? (
        <CreateItemDialog
          weddingUuid={weddingUuid}
          open={createOpen}
          onOpenChange={setCreateOpen}
          onSuccess={() => {
            setCreateOpen(false);
            invalidateItems();
          }}
        />
      ) : null}

      {editItem ? (
        <EditItemDialog
          item={editItem}
          weddingUuid={weddingUuid}
          open={Boolean(editItem)}
          onOpenChange={(open) => {
            if (!open) setEditItem(null);
          }}
          onSuccess={() => {
            setEditItem(null);
            invalidateItems();
          }}
        />
      ) : null}

      {expenseItem ? (
        <Suspense fallback={null}>
          <CreateExpenseDialog
            weddingUuid={weddingUuid}
            open={Boolean(expenseItem)}
            initialItem={expenseItem}
            onOpenChange={(open) => {
              if (!open) setExpenseItem(null);
            }}
            onSuccess={async (createdExpense?: ExpenseOut) => {
              const targetItemUuid = expenseItem.uuid;
              setExpenseItem(null);
              invalidateWeddingFinanceQueries(queryClient, weddingUuid);
              if (!createdExpense?.uuid) {
                invalidateItems();
                return;
              }
              try {
                await updateItem({
                  uuid: targetItemUuid,
                  data: { expense: createdExpense.uuid },
                });
                invalidateItems();
                toast.success("Item vinculado à nova despesa!");
              } catch {
                toast.warning(
                  "Despesa criada, mas não foi possível vincular o item automaticamente. Edite o item para vinculá-lo.",
                );
              }
            }}
          />
        </Suspense>
      ) : null}

      <Dialog
        open={Boolean(discardItemTarget)}
        onOpenChange={(open) => {
          if (!open) {
            setDiscardItemTarget(null);
            setRejectionReason("");
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Descartar Item do Escopo</DialogTitle>
            <DialogDescription>
              Informe a justificativa técnica ou solicitação dos noivos para
              desconsiderar este item (obrigatório).
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-col gap-2 py-4">
            <label htmlFor="logistics-rejection-reason" className="text-sm font-medium">
              Motivo do Descarte *
            </label>
            <Textarea
              id="logistics-rejection-reason"
              placeholder="Ex: Fornecedor já inclui este material no pacote contratado."
              value={rejectionReason}
              onChange={(e) => setRejectionReason(e.target.value)}
              rows={3}
            />
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setDiscardItemTarget(null);
                setRejectionReason("");
              }}
            >
              Cancelar
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={!rejectionReason.trim() || isDiscarding}
              onClick={() =>
                handleConfirmDiscard(rejectionReason.trim(), () =>
                  setRejectionReason(""),
                )
              }
            >
              Confirmar Descarte
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDeleteDialog
        open={Boolean(deletingItem)}
        onOpenChange={(open) => {
          if (!open) setDeletingItem(null);
        }}
        title="Excluir Item"
        description="Esta ação removerá permanentemente o item e seus vínculos."
        itemName={deletingItem?.name ?? ""}
        onConfirm={handleConfirmDelete}
        isPending={isDeleting}
      />
    </div>
  );
}
