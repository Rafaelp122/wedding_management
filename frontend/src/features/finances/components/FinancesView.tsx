import { lazy, Suspense, useMemo } from "react";
import {
  AlertTriangle,
  BarChart3,
  ChevronDown,
  ChevronUp,
  Pencil,
  Plus,
  Receipt,
  Search,
  Wallet,
  CheckCircle2,
  Coins,
} from "lucide-react";

import {
  FilterChips,
  SectionCard,
  TabSummaryBar,
  type FilterChipOption,
  type TabSummaryItem,
} from "@/components/layouts";
import { DataPagination } from "@/components/data-pagination";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { formatCurrencyBRCompact } from "@/lib/formatters";
import {
  WEDDING_EXPENSES_PAGE_SIZE,
  useFinancesView,
  type ExpenseStatusFilter,
} from "@/features/finances/hooks/useFinancesView";
import { WeddingFinancesGroupsSummary } from "./FinancesGroupsSummary";
import { WeddingExpensesTable } from "./expenses/ExpensesTable";
import { EditBudgetCapDialog } from "./budgets/EditBudgetCapDialog";

const WeddingFinancesDistributionChart = lazy(() =>
  import("./FinancesDistributionChart").then((m) => ({
    default: m.WeddingFinancesDistributionChart,
  })),
);

const CreateExpenseDialog = lazy(() =>
  import("./expenses/CreateExpenseDialog").then((m) => ({
    default: m.CreateExpenseDialog,
  })),
);

const EditExpenseDialog = lazy(() =>
  import("./expenses/EditExpenseDialog").then((m) => ({
    default: m.EditExpenseDialog,
  })),
);

const DeleteExpenseDialog = lazy(() =>
  import("./expenses/DeleteExpenseDialog").then((m) => ({
    default: m.DeleteExpenseDialog,
  })),
);

const ExpenseDetailSheet = lazy(() =>
  import("./expenses/ExpenseDetailSheet").then((m) => ({
    default: m.ExpenseDetailSheet,
  })),
);

const STATUS_FILTER_OPTIONS: FilterChipOption<ExpenseStatusFilter>[] = [
  { value: "all", label: "Todas" },
  { value: "OVERDUE", label: "Atrasadas" },
  { value: "PENDING", label: "Pendentes" },
  { value: "PARTIALLY_PAID", label: "Parcial" },
  { value: "SETTLED", label: "Quitadas" },
];

interface WeddingFinancesViewProps {
  weddingUuid: string;
}

export function WeddingFinancesView({ weddingUuid }: WeddingFinancesViewProps) {
  const {
    budget,
    categories,
    summary,
    isSummaryLoading,
    isLoading: isBudgetLoading,
    isEditing,
    editTotal,
    isSaving,
    totalEstimated,
    totalSpent,
    setEditTotal,
    handleEditInit,
    handleSave,
    handleCancelEdit,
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
  } = useFinancesView(weddingUuid);

  const estimated = summary ? Number(summary.total_estimated) : totalEstimated;
  const committed = summary ? Number(summary.total_committed) : 0;
  const paid = summary ? Number(summary.total_paid) : totalSpent;
  const overdueAmount = summary ? Number(summary.total_overdue) : 0;
  const overdueCount = summary?.overdue_count ?? 0;
  const balance = estimated - paid;

  const summaryItems = useMemo<TabSummaryItem[]>(
    () => [
      {
        id: "estimated",
        label: "Orçado",
        value: formatCurrencyBRCompact(estimated),
        subtitle:
          budget?.comparison_percentage != null
            ? `${Math.abs(budget.comparison_percentage)}% ${
                budget.comparison_percentage >= 0 ? "acima" : "abaixo"
              } da média`
            : undefined,
        icon: Wallet,
      },
      {
        id: "committed",
        label: "Comprometido",
        value: formatCurrencyBRCompact(committed),
        subtitle: `${summary?.expenses_count ?? 0} despesa(s)`,
        icon: Coins,
      },
      {
        id: "paid",
        label: "Pago",
        value: formatCurrencyBRCompact(paid),
        progress: estimated > 0 ? (paid / estimated) * 100 : 0,
        tone: paid > estimated && estimated > 0 ? "destructive" : "default",
        icon: CheckCircle2,
      },
      {
        id: "balance-overdue",
        label: overdueCount > 0 ? "Atrasadas" : "Saldo Disponível",
        value:
          overdueCount > 0
            ? formatCurrencyBRCompact(overdueAmount)
            : formatCurrencyBRCompact(balance),
        subtitle:
          overdueCount > 0
            ? `${overdueCount} parcela(s) vencida(s)`
            : undefined,
        tone:
          overdueCount > 0 || balance < 0 ? "destructive" : "default",
        icon: overdueCount > 0 ? AlertTriangle : Wallet,
      },
    ],
    [
      estimated,
      committed,
      paid,
      overdueCount,
      overdueAmount,
      balance,
      budget?.comparison_percentage,
      summary?.expenses_count,
    ],
  );

  return (
    <div className="space-y-6 pb-10">
      {/* Resumo Financeiro Operacional */}
      {isSummaryLoading ? (
        <Skeleton className="h-28 w-full rounded-xl" />
      ) : (
        <TabSummaryBar
          items={summaryItems}
          actions={
            <>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="gap-1.5"
                onClick={handleEditInit}
                disabled={!budget}
              >
                <Pencil className="size-3.5" aria-hidden="true" />
                Editar Teto
              </Button>
              <Button
                type="button"
                size="sm"
                className="gap-1.5"
                onClick={() => setCreateDialogOpen(true)}
              >
                <Plus className="size-3.5" aria-hidden="true" />
                Nova Despesa
              </Button>
            </>
          }
        />
      )}

      {/* Despesas (lista principal paginada 10/página) + Categorias */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 min-w-0">
          <SectionCard
            id="expenses-section"
            icon={Receipt}
            title="Despesas"
            count={totalCount}
            description="Lançamentos financeiros, parcelas e status de pagamento do evento."
            subHeader={
              <div className="space-y-3">
                <FilterChips
                  options={STATUS_FILTER_OPTIONS}
                  value={statusFilter}
                  onChange={handleStatusFilterChange}
                  ariaLabel="Filtrar despesas por status"
                />
                <div className="flex flex-col sm:flex-row gap-2">
                  <div className="relative flex-1">
                    <Search
                      className="size-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                      aria-hidden="true"
                    />
                    <Input
                      value={search}
                      onChange={(e) => handleSearchChange(e.target.value)}
                      placeholder="Buscar por despesa, categoria ou contrato..."
                      className="pl-9 h-9"
                      aria-label="Buscar despesas"
                    />
                  </div>
                  <Select
                    value={categoryFilter}
                    onValueChange={handleCategoryFilterChange}
                  >
                    <SelectTrigger
                      className="w-full sm:w-52 h-9"
                      aria-label="Filtrar por categoria"
                    >
                      <SelectValue placeholder="Todas as categorias" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">Todas as categorias</SelectItem>
                      {categories.map((cat) => (
                        <SelectItem key={cat.uuid} value={cat.uuid}>
                          {cat.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            }
            footer={
              totalCount > WEDDING_EXPENSES_PAGE_SIZE ? (
                <DataPagination
                  compact
                  from={paginationInfo.from}
                  to={paginationInfo.to}
                  totalCount={paginationInfo.totalCount}
                  totalPages={paginationInfo.totalPages}
                  currentPage={paginationInfo.page}
                  hasPrevious={paginationInfo.hasPrevious}
                  hasNext={paginationInfo.hasNext}
                  onPrevious={pagination.previousPage}
                  onNext={pagination.nextPage}
                  onGoToPage={pagination.goToPage}
                />
              ) : null
            }
          >
            {isExpensesLoading ? (
              <Skeleton className="h-64 w-full rounded-lg" />
            ) : (
              <WeddingExpensesTable
                expenses={expenses}
                onEditExpense={setEditingExpense}
                onDeleteExpense={setDeletingExpense}
                onDetailExpense={setDetailExpense}
                emptyAction={
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => setCreateDialogOpen(true)}
                  >
                    <Plus className="size-3.5 mr-1.5" />
                    Adicionar Despesa
                  </Button>
                }
              />
            )}
          </SectionCard>
        </div>

        <div className="min-w-0">
          {isBudgetLoading ? (
            <Skeleton className="h-80 w-full rounded-xl" />
          ) : (
            <WeddingFinancesGroupsSummary
              categories={categories}
              weddingUuid={weddingUuid}
              onCategoryChanged={handleFinanceChanged}
            />
          )}
        </div>
      </div>

      {/* Gráfico de Distribuição — recolhível no rodapé (fechado por padrão) */}
      <div className="rounded-xl border border-border bg-card shadow-soft overflow-hidden">
        <button
          type="button"
          onClick={() => setChartOpen((prev) => !prev)}
          aria-expanded={chartOpen}
          className="w-full flex items-center justify-between px-4 sm:px-5 py-3.5 text-left hover:bg-muted/40 transition-colors cursor-pointer"
        >
          <span className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <BarChart3 className="size-4 text-primary" aria-hidden="true" />
            Análise Visual: Distribuição por Categoria
          </span>
          {chartOpen ? (
            <ChevronUp className="size-4 text-muted-foreground" aria-hidden="true" />
          ) : (
            <ChevronDown className="size-4 text-muted-foreground" aria-hidden="true" />
          )}
        </button>

        {chartOpen ? (
          <div className="p-4 sm:p-5 border-t border-border">
            <Suspense
              fallback={
                <div className="h-80 rounded-xl bg-muted/20 animate-pulse" />
              }
            >
              <WeddingFinancesDistributionChart categories={categories} />
            </Suspense>
          </div>
        ) : null}
      </div>

      {/* Dialog de edição do teto global */}
      <EditBudgetCapDialog
        open={isEditing}
        value={editTotal}
        isSaving={isSaving}
        onValueChange={setEditTotal}
        onCancel={handleCancelEdit}
        onSave={handleSave}
      />

      {createDialogOpen ? (
        <Suspense fallback={null}>
          <CreateExpenseDialog
            weddingUuid={weddingUuid}
            open={createDialogOpen}
            onOpenChange={setCreateDialogOpen}
            onSuccess={handleExpenseCreated}
          />
        </Suspense>
      ) : null}

      {editingExpense ? (
        <Suspense fallback={null}>
          <EditExpenseDialog
            expense={editingExpense}
            weddingUuid={weddingUuid}
            open={Boolean(editingExpense)}
            onOpenChange={(open) => {
              if (!open) setEditingExpense(null);
            }}
            onSuccess={() => {
              setEditingExpense(null);
              handleFinanceChanged();
            }}
          />
        </Suspense>
      ) : null}

      {deletingExpense ? (
        <Suspense fallback={null}>
          <DeleteExpenseDialog
            expense={deletingExpense}
            open={Boolean(deletingExpense)}
            onOpenChange={(open) => {
              if (!open) setDeletingExpense(null);
            }}
            onSuccess={() => {
              setDeletingExpense(null);
              handleFinanceChanged();
            }}
          />
        </Suspense>
      ) : null}

      {detailExpense ? (
        <Suspense fallback={null}>
          <ExpenseDetailSheet
            expense={detailExpense}
            weddingUuid={weddingUuid}
            open={Boolean(detailExpense)}
            onOpenChange={(open) => {
              if (!open) setDetailExpense(null);
            }}
          />
        </Suspense>
      ) : null}
    </div>
  );
}
