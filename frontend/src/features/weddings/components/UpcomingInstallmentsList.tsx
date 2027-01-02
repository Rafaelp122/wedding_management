import { memo } from "react";
import { ChevronRight, Wallet } from "lucide-react";
import type { WeddingDashboardOut } from "@/api/generated/v1/models/weddingDashboardOut";
import { EmptySectionState } from "@/components/layouts";
import { formatCurrencyBRCompact, formatDateBR } from "@/lib/formatters";

type UpcomingInstallment = NonNullable<WeddingDashboardOut["upcoming_installments"]>[number];

interface UpcomingInstallmentsListProps {
  installments: UpcomingInstallment[];
  onInstallmentClick?: (installment: UpcomingInstallment) => void;
}

export const UpcomingInstallmentsList = memo(function UpcomingInstallmentsList({
  installments,
  onInstallmentClick,
}: UpcomingInstallmentsListProps) {
  if (installments.length === 0) {
    return (
      <EmptySectionState
        icon={Wallet}
        title="Nenhum pagamento próximo."
        description="Não há parcelas pendentes ou atrasadas para os próximos 30 dias."
        variant="compact"
      />
    );
  }

  return (
    <div className="space-y-3">
      {installments.map((inst) => {
        const isOverdue = inst.status === "OVERDUE";
        const expenseTitle = inst.expense_name?.trim() || "Despesa";
        const content = (
          <>
            <div className="min-w-0 flex-1 text-left">
              <p className="text-sm font-medium text-foreground truncate">
                {expenseTitle}
              </p>
              <p className="text-xs text-muted-foreground mt-0.5">
                Parcela #{inst.installment_number} •{" "}
                {formatDateBR(inst.due_date, {
                  day: "2-digit",
                  month: "short",
                })}
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <div className="text-right">
                <p className="text-sm font-semibold tabular-nums text-foreground">
                  {formatCurrencyBRCompact(Number(inst.amount), 0)}
                </p>
                <p
                  className={
                    isOverdue
                      ? "text-xs text-destructive mt-0.5 font-medium"
                      : "text-xs text-amber-600 dark:text-amber-400 mt-0.5 font-medium"
                  }
                >
                  {isOverdue ? "Atrasado" : "Pendente"}
                </p>
              </div>
              {onInstallmentClick ? (
                <ChevronRight
                  className="size-4 text-muted-foreground shrink-0"
                  aria-hidden="true"
                />
              ) : null}
            </div>
          </>
        );

        if (onInstallmentClick) {
          return (
            <button
              key={inst.uuid}
              type="button"
              onClick={() => onInstallmentClick(inst)}
              className="w-full flex items-center justify-between p-3.5 rounded-lg border border-border hover:bg-muted/50 transition-colors cursor-pointer"
            >
              {content}
            </button>
          );
        }

        return (
          <div
            key={inst.uuid}
            className="flex items-center justify-between p-3.5 rounded-lg border border-border"
          >
            {content}
          </div>
        );
      })}
    </div>
  );
});
