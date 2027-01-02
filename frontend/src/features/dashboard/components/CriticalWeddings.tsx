import { Link } from "react-router-dom";
import { ArrowRight, AlertTriangle, Clock, DollarSign } from "lucide-react";
import { SectionCard } from "@/components/layouts";
import { Badge } from "@/components/ui/badge";
import type { CriticalWeddingOut } from "@/api/generated/v1/models/criticalWeddingOut";

interface CriticalWeddingsProps {
  weddings: CriticalWeddingOut[];
}

function daysBadge(days: number) {
  if (days <= 30) {
    return { variant: "destructive" as const, label: `${days}d` };
  }
  if (days <= 90) {
    return { variant: "outline" as const, label: `${days}d` };
  }
  return { variant: "secondary" as const, label: `${days}d` };
}

function reasonLine(w: CriticalWeddingOut): string | null {
  const parts: string[] = [];
  if (w.overdue_tasks > 0) {
    parts.push(`${w.overdue_tasks} tarefa${w.overdue_tasks > 1 ? "s" : ""} atrasada${w.overdue_tasks > 1 ? "s" : ""}`);
  }
  if (w.overdue_installments > 0) {
    parts.push(`${w.overdue_installments} parcela${w.overdue_installments > 1 ? "s" : ""} vencida${w.overdue_installments > 1 ? "s" : ""}`);
  }
  if (parts.length > 0) return parts.join(" • ");
  if (w.days_until <= 60 && w.incomplete_tasks > 0) {
    return "Revisar planejamento";
  }
  if (w.days_until <= 30) {
    return "Evento próximo — revisar pendências";
  }
  return null;
}

export function CriticalWeddings({ weddings }: CriticalWeddingsProps) {
  if (weddings.length === 0) return null;

  return (
    <SectionCard
      icon={AlertTriangle}
      title="Casamentos que Precisam de Atenção"
      count={weddings.length}
      description="Eventos nos próximos 90 dias com pendências críticas."
      className="border-destructive/30"
      headerClassName="bg-destructive/5 border-destructive/20"
    >
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {weddings.map((w) => {
          const badge = daysBadge(w.days_until);
          const reason = reasonLine(w);
          return (
            <Link
              key={w.uuid}
              to={`/weddings/${w.uuid}`}
              className="block p-4 rounded-lg border border-border bg-card hover:bg-muted/50 transition-colors group"
            >
              <div className="flex items-start justify-between mb-1">
                <p className="text-sm font-semibold text-foreground truncate pr-2">
                  {w.groom_name} &amp; {w.bride_name}
                </p>
                <Badge variant={badge.variant} className="shrink-0 text-[10px] h-5">
                  {badge.label}
                </Badge>
              </div>
              {reason ? (
                <p className="text-xs text-destructive font-medium mb-2">
                  {reason}
                </p>
              ) : null}
              <div className="flex items-center gap-3 text-xs text-muted-foreground mt-1">
                {w.incomplete_tasks > 0 ? (
                  <span className="flex items-center gap-1">
                    <Clock className="size-3" aria-hidden="true" />
                    {w.incomplete_tasks} pendente{w.incomplete_tasks > 1 ? "s" : ""}
                  </span>
                ) : null}
                {w.pending_installments > 0 ? (
                  <span className="flex items-center gap-1">
                    <DollarSign className="size-3" aria-hidden="true" />
                    {w.pending_installments} parcela{w.pending_installments > 1 ? "s" : ""}
                  </span>
                ) : null}
              </div>
              <div className="flex items-center justify-end mt-2">
                <span className="text-xs text-primary group-hover:underline flex items-center gap-1">
                  Ver detalhes <ArrowRight className="size-3" aria-hidden="true" />
                </span>
              </div>
            </Link>
          );
        })}
      </div>
    </SectionCard>
  );
}
