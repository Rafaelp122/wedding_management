import { useState } from "react";
import { Link } from "react-router-dom";
import { Wallet, ArrowRight, AlertCircle } from "lucide-react";
import { SectionCard } from "@/components/layouts";
import { useFinancesInstallmentsList } from "@/api/generated/v1/endpoints/finances/finances";
import { formatCurrencyBRCompact, formatDateBR } from "@/lib/formatters";
import { pluralize } from "../utils";

const PERIOD_OPTIONS = [7, 14, 30] as const;

export function UpcomingInstallments() {
  const [days, setDays] = useState<number>(7);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const cutoff = new Date(today);
  cutoff.setDate(cutoff.getDate() + days);

  const dueDateGte = today.toLocaleDateString("sv");
  const dueDateLte = cutoff.toLocaleDateString("sv");

  const { data } = useFinancesInstallmentsList({
    status: "PENDING",
    due_date_gte: dueDateGte,
    due_date_lte: dueDateLte,
  });

  const installments = (data?.data?.items ?? []).sort(
    (a, b) => new Date(a.due_date).getTime() - new Date(b.due_date).getTime(),
  );

  if (installments.length === 0) return null;

  return (
    <SectionCard
      icon={AlertCircle}
      title="Parcelas a Vencer"
      count={installments.length}
      description={`${installments.length} ${pluralize(installments.length, "pendente")} nos próximos ${days} dias.`}
      headerAction={
        <div className="flex items-center gap-0.5 bg-background rounded-md border border-border p-0.5">
          {PERIOD_OPTIONS.map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDays(d)}
              className={`px-2 py-0.5 text-xs rounded-sm font-medium transition-colors cursor-pointer ${
                days === d
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {d}d
            </button>
          ))}
        </div>
      }
    >
      <div className="space-y-3">
        {installments.map((inst) => (
          <div
            key={inst.uuid}
            className="flex items-center justify-between p-3 rounded-lg border border-border bg-card hover:bg-muted/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className="size-9 rounded-full flex items-center justify-center bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 shrink-0">
                <Wallet className="size-4" aria-hidden="true" />
              </div>
              <div>
                <p className="text-sm font-medium text-foreground">
                  Parcela #{inst.installment_number}
                </p>
                <p className="text-xs text-muted-foreground">
                  Vencimento:{" "}
                  {formatDateBR(inst.due_date, { day: "2-digit", month: "short" })}
                </p>
              </div>
            </div>
            <div className="text-right">
              <p className="text-sm font-mono font-semibold tabular-nums text-foreground">
                {formatCurrencyBRCompact(Number(inst.amount))}
              </p>
              {inst.wedding ? (
                <Link
                  to={
                    inst.expense
                      ? `/weddings/${inst.wedding}?tab=finances&expense_id=${inst.expense}`
                      : `/weddings/${inst.wedding}?tab=finances`
                  }
                  className="text-xs text-primary hover:underline flex items-center gap-1 justify-end mt-0.5"
                >
                  Ver finanças <ArrowRight className="size-3" aria-hidden="true" />
                </Link>
              ) : null}
            </div>
          </div>
        ))}
      </div>
    </SectionCard>
  );
}
