import { useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CalendarHeart,
  CheckSquare,
  Clock,
  FileText,
  Wallet,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import type { WeddingOut } from "@/api/generated/v1/models/weddingOut";
import type { WeddingDashboardOut } from "@/api/generated/v1/models/weddingDashboardOut";
import type { WeddingParticipantOut } from "@/api/generated/v1/models/weddingParticipantOut";
import {
  getWeddingsListQueryKey,
  getWeddingsReadQueryKey,
  useRemoveWeddingParticipant,
} from "@/api/generated/v1/endpoints/weddings/weddings";
import {
  SectionCard,
  TabSummaryBar,
  type TabSummaryItem,
} from "@/components/layouts";
import { Button } from "@/components/ui/button";
import { WeddingBudgetBreakdown } from "@/features/dashboard/components/WeddingBudgetBreakdown";
import { formatCurrencyBRCompact } from "@/lib/formatters";
import { AddParticipantDialog } from "./AddParticipantDialog";
import { PlannerContractDialog } from "./PlannerContractDialog";
import { PlannerContractSection } from "./PlannerContractSection";
import { UpcomingInstallmentsList } from "./UpcomingInstallmentsList";
import { UrgentTasksList } from "./UrgentTasksList";
import { WeddingParticipantsSection } from "./WeddingParticipantsSection";

type UpcomingInstallment = NonNullable<
  WeddingDashboardOut["upcoming_installments"]
>[number];

interface WeddingOverviewProps {
  wedding: WeddingOut;
  overview?: WeddingDashboardOut | null;
  onNavigateToPlanning?: (taskUuid?: string) => void;
  onNavigateToFinances?: (expenseUuid?: string) => void;
  onNavigateToContracts?: () => void;
  onEditContract?: () => void;
}

export function WeddingOverview({
  wedding,
  overview,
  onNavigateToPlanning,
  onNavigateToFinances,
  onNavigateToContracts,
  onEditContract,
}: WeddingOverviewProps) {
  const [contractDialogOpen, setContractDialogOpen] = useState(false);
  const [participantDialogOpen, setParticipantDialogOpen] = useState(false);
  const queryClient = useQueryClient();

  const removeParticipantMutation = useRemoveWeddingParticipant({
    mutation: {
      onSuccess: () => {
        toast.success("Participante desvinculado com sucesso.");
        queryClient.invalidateQueries({
          queryKey: getWeddingsReadQueryKey(wedding.uuid),
        });
        queryClient.invalidateQueries({
          queryKey: getWeddingsListQueryKey(),
        });
      },
      onError: () => {
        toast.error("Erro ao remover participante.");
      },
    },
  });

  const handleRemoveParticipant = (participant: WeddingParticipantOut) => {
    removeParticipantMutation.mutate({
      uuid: wedding.uuid,
      participantUuid: participant.uuid,
    });
  };

  const handleEditContract = () => {
    if (onEditContract) {
      onEditContract();
    } else {
      setContractDialogOpen(true);
    }
  };

  const handleInstallmentClick = (inst: UpcomingInstallment) => {
    onNavigateToFinances?.(inst.expense_uuid ?? undefined);
  };

  const urgentTasks = (overview?.urgent_tasks ?? []).slice(0, 3);
  const upcomingInstallments = (overview?.upcoming_installments ?? []).slice(0, 5);
  const categoriesSummary = overview?.categories_summary ?? [];

  const totalAllocated = Number(overview?.total_allocated ?? 0);
  const totalSpent = Number(overview?.total_spent ?? 0);
  const totalBudgetBase = Number(wedding.total_budget ?? 0) || totalAllocated;
  const budgetPct = overview?.budget_percentage_used ?? 0;

  const summaryItems = useMemo<TabSummaryItem[]>(() => {
    const tasksCompleted = overview?.tasks_completed ?? 0;
    const tasksTotal = overview?.tasks_total ?? 0;
    const contractsSigned = overview?.contracts_signed ?? 0;
    const contractsTotal = overview?.contracts_total ?? 0;

    return [
      {
        id: "countdown",
        label: "Contagem Regressiva",
        value: overview?.days_until_wedding ?? "—",
        subtitle: "dias para o grande dia",
        icon: CalendarHeart,
      },
      {
        id: "financial-health",
        label: "Saúde Financeira",
        value: `${budgetPct}%`,
        subtitle:
          totalBudgetBase > 0 || totalSpent > 0
            ? `${formatCurrencyBRCompact(totalSpent)} / ${formatCurrencyBRCompact(totalBudgetBase)}`
            : "utilizado",
        progress: budgetPct,
        tone:
          budgetPct > 100
            ? "destructive"
            : budgetPct >= 90
              ? "warning"
              : "default",
        icon: Wallet,
      },
      {
        id: "tasks",
        label: "Tarefas Concluídas",
        value: `${tasksCompleted}/${tasksTotal}`,
        subtitle: "entregues",
        progress:
          tasksTotal > 0 ? Math.round((tasksCompleted / tasksTotal) * 100) : 0,
        icon: CheckSquare,
      },
      {
        id: "contracts",
        label: "Contratos",
        value: `${contractsSigned}/${contractsTotal}`,
        subtitle: "assinados",
        progress:
          contractsTotal > 0
            ? Math.round((contractsSigned / contractsTotal) * 100)
            : 0,
        icon: FileText,
      },
    ];
  }, [overview, budgetPct, totalSpent, totalBudgetBase]);

  return (
    <div className="space-y-6">
      {/* Faixa Executiva de KPIs */}
      <TabSummaryBar
        items={summaryItems}
        actions={
          onNavigateToContracts ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={onNavigateToContracts}
            >
              Ver contratos
              <ArrowRight className="size-3.5" aria-hidden="true" />
            </Button>
          ) : undefined
        }
      />

      {/* Breakdown de Orçamento por Categoria */}
      <WeddingBudgetBreakdown
        categories={categoriesSummary}
        totalAllocated={overview?.total_allocated}
        totalSpent={overview?.total_spent}
      />

      {/* Contrato de Assessoria */}
      <PlannerContractSection
        contract={wedding.planner_contract}
        onEditContract={handleEditContract}
        onViewContracts={onNavigateToContracts}
      />

      {/* Participantes & Contratantes do Evento */}
      <WeddingParticipantsSection
        participants={wedding.participants}
        onAddParticipant={() => setParticipantDialogOpen(true)}
        onRemoveParticipant={handleRemoveParticipant}
        isRemoving={removeParticipantMutation.isPending}
      />

      {/* Previews Acionáveis (Top 3 Tarefas / Top 5 Vencimentos) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SectionCard
          icon={AlertCircle}
          title="Ações Necessárias"
          count={urgentTasks.length}
          headerAction={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-8 gap-1"
              onClick={() => onNavigateToPlanning?.()}
            >
              Ver planejamento <ArrowRight className="size-4" />
            </Button>
          }
        >
          <UrgentTasksList
            tasks={urgentTasks}
            onTaskClick={
              onNavigateToPlanning
                ? (taskUuid) => onNavigateToPlanning(taskUuid)
                : undefined
            }
          />
        </SectionCard>

        <SectionCard
          icon={Clock}
          title="Próximos Vencimentos"
          count={upcomingInstallments.length}
          headerAction={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-8 gap-1"
              onClick={() => onNavigateToFinances?.()}
            >
              Ver finanças <ArrowRight className="size-4" />
            </Button>
          }
        >
          <UpcomingInstallmentsList
            installments={upcomingInstallments}
            onInstallmentClick={
              onNavigateToFinances ? handleInstallmentClick : undefined
            }
          />
        </SectionCard>
      </div>

      {contractDialogOpen ? (
        <PlannerContractDialog
          weddingUuid={wedding.uuid}
          contract={wedding.planner_contract}
          open={contractDialogOpen}
          onOpenChange={setContractDialogOpen}
        />
      ) : null}

      {participantDialogOpen ? (
        <AddParticipantDialog
          weddingUuid={wedding.uuid}
          open={participantDialogOpen}
          onOpenChange={setParticipantDialogOpen}
        />
      ) : null}
    </div>
  );
}
