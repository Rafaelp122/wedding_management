import { useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CalendarHeart,
  Clock,
  FileText,
  Package,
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
  EmptySectionState,
  SectionCard,
  TabSummaryBar,
  type TabSummaryItem,
} from "@/components/layouts";
import { Button } from "@/components/ui/button";
import { formatCurrencyBRCompact } from "@/lib/formatters";
import { AddParticipantDialog } from "./AddParticipantDialog";
import { PlannerContractDialog } from "./PlannerContractDialog";
import { PlannerContractSection } from "./PlannerContractSection";
import { UpcomingEventsList } from "./UpcomingEventsList";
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
  onNavigateToLogistics?: () => void;
  onEditContract?: () => void;
}

/**
 * Aba Visão Geral do detalhe do casamento (Smart Container, ADR-024).
 * Reúne saúde executiva das frentes, próximos passos acionáveis e ficha
 * cadastral do evento (participantes e contrato da assessoria).
 */
export function WeddingOverview({
  wedding,
  overview,
  onNavigateToPlanning,
  onNavigateToFinances,
  onNavigateToContracts,
  onNavigateToLogistics,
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
  const upcomingEvents = (overview?.upcoming_events ?? []).slice(0, 3);
  const upcomingInstallments = (overview?.upcoming_installments ?? []).slice(0, 5);
  const hasPlanningItems = urgentTasks.length > 0 || upcomingEvents.length > 0;

  const totalAllocated = Number(overview?.total_allocated ?? 0);
  const totalSpent = Number(overview?.total_spent ?? 0);
  const totalBudgetBase = Number(wedding.total_budget ?? 0) || totalAllocated;
  const budgetPct = overview?.budget_percentage_used ?? 0;
  const overdueInstallmentsCount = overview?.overdue_installments_count ?? 0;

  const logisticsSummary = overview?.logistics_summary;
  const logisticsTotal = logisticsSummary?.total ?? 0;
  const logisticsIncluded = logisticsSummary?.included ?? 0;
  const logisticsDelivered = logisticsSummary?.delivered ?? 0;
  const logisticsToQuote = logisticsSummary?.to_quote ?? 0;
  const logisticsTarget = logisticsIncluded > 0 ? logisticsIncluded : logisticsTotal;

  const summaryItems = useMemo<TabSummaryItem[]>(() => {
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
        label: "Finanças",
        value: `${budgetPct}%`,
        subtitle:
          overdueInstallmentsCount > 0
            ? `${overdueInstallmentsCount} ${overdueInstallmentsCount === 1 ? "parcela vencida" : "parcelas vencidas"}`
            : totalBudgetBase > 0 || totalSpent > 0
              ? `${formatCurrencyBRCompact(totalSpent)} / ${formatCurrencyBRCompact(totalBudgetBase)}`
              : "utilizado",
        progress: budgetPct,
        tone:
          overdueInstallmentsCount > 0 || budgetPct > 100
            ? "destructive"
            : budgetPct >= 90
              ? "warning"
              : "default",
        icon: Wallet,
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
      {
        id: "logistics",
        label: "Logística",
        value: `${logisticsDelivered}/${logisticsTarget}`,
        subtitle:
          logisticsToQuote > 0
            ? `${logisticsToQuote} a cotar`
            : "entregues",
        progress:
          logisticsTarget > 0
            ? Math.round((logisticsDelivered / logisticsTarget) * 100)
            : 0,
        icon: Package,
      },
    ];
  }, [
    overview,
    budgetPct,
    overdueInstallmentsCount,
    totalSpent,
    totalBudgetBase,
    logisticsDelivered,
    logisticsTarget,
    logisticsToQuote,
  ]);

  return (
    <div className="space-y-6 pb-10">
      {/* Faixa Executiva das Frentes */}
      <TabSummaryBar
        items={summaryItems}
        actions={
          onNavigateToLogistics ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={onNavigateToLogistics}
            >
              Ver logística
              <ArrowRight className="size-3.5" aria-hidden="true" />
            </Button>
          ) : undefined
        }
      />

      {/* O que exige ação agora */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SectionCard
          icon={AlertCircle}
          title="Atenção no Planejamento"
          count={urgentTasks.length + upcomingEvents.length}
          description="Tarefas urgentes e próximos eventos operacionais."
          headerAction={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-8 gap-1"
              onClick={() => onNavigateToPlanning?.()}
            >
              Ver planejamento <ArrowRight className="size-4" aria-hidden="true" />
            </Button>
          }
        >
          {hasPlanningItems ? (
            <div className="space-y-4">
              {urgentTasks.length > 0 ? (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                    Tarefas Urgentes
                  </p>
                  <UrgentTasksList
                    tasks={urgentTasks}
                    onTaskClick={
                      onNavigateToPlanning
                        ? (taskUuid) => onNavigateToPlanning(taskUuid)
                        : undefined
                    }
                  />
                </div>
              ) : null}

              {upcomingEvents.length > 0 ? (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                    Próximos Eventos
                  </p>
                  <UpcomingEventsList
                    events={upcomingEvents}
                    onEventClick={
                      onNavigateToPlanning
                        ? () => onNavigateToPlanning()
                        : undefined
                    }
                  />
                </div>
              ) : null}
            </div>
          ) : (
            <EmptySectionState
              icon={AlertCircle}
              title="Tudo em dia por aqui!"
              description="Nenhuma tarefa urgente ou evento próximo no momento."
              variant="compact"
            />
          )}
        </SectionCard>

        <SectionCard
          icon={Clock}
          title="Próximos Vencimentos"
          count={upcomingInstallments.length}
          description="Parcelas atrasadas ou a vencer nos próximos 30 dias."
          headerAction={
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-8 gap-1"
              onClick={() => onNavigateToFinances?.()}
            >
              Ver finanças <ArrowRight className="size-4" aria-hidden="true" />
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

      {/* Ficha do casamento */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <WeddingParticipantsSection
          participants={wedding.participants}
          onAddParticipant={() => setParticipantDialogOpen(true)}
          onRemoveParticipant={handleRemoveParticipant}
          isRemoving={removeParticipantMutation.isPending}
        />

        <PlannerContractSection
          contract={wedding.planner_contract}
          onEditContract={handleEditContract}
          onViewContracts={onNavigateToContracts}
        />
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
