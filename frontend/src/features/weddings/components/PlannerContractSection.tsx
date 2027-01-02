import { memo } from "react";
import type { PlannerContractOut } from "@/api/generated/v1/models/plannerContractOut";
import { EmptySectionState, SectionCard } from "@/components/layouts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatCurrencyBRCompact, formatDateBR } from "@/lib/formatters";
import {
  FileSignature,
  Pencil,
  Plus,
  Calendar,
  Layers,
  Hash,
  ArrowRight,
} from "lucide-react";

interface PlannerContractSectionProps {
  contract?: PlannerContractOut | null;
  onEditContract: () => void;
  onViewContracts?: () => void;
}

const SERVICE_TIER_LABELS: Record<string, string> = {
  COMPLETA: "Assessoria Completa",
  PARCIAL: "Assessoria Parcial",
  FINAL: "Assessoria Final / Cerimonial",
};

const CONTRACT_STATUS_MAP: Record<
  string,
  { label: string; variant: "default" | "secondary" | "destructive" | "outline" }
> = {
  DRAFT: { label: "Rascunho", variant: "outline" },
  SIGNED: { label: "Assinado", variant: "default" },
  CANCELED: { label: "Cancelado", variant: "destructive" },
};

/**
 * Componente de apresentação (Dumb) para exibição do contrato de honorários da assessoria.
 * Totalmente síncrono e orientado a propriedades (ADR-024).
 */
export const PlannerContractSection = memo(function PlannerContractSection({
  contract,
  onEditContract,
  onViewContracts,
}: PlannerContractSectionProps) {
  if (!contract) {
    return (
      <SectionCard
        icon={FileSignature}
        title="Contrato da Assessoria"
        description="Honorários e escopo de atendimento acordados."
        headerAction={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onEditContract}
            className="w-full sm:w-auto gap-1.5"
          >
            <Plus className="size-4" aria-hidden="true" />
            Definir Contrato
          </Button>
        }
      >
        <EmptySectionState
          icon={FileSignature}
          title="Nenhum contrato de honorários cadastrado."
          description="Defina escopo, valor e parcelas do atendimento da assessoria para este casamento."
          variant="compact"
        />
      </SectionCard>
    );
  }

  const serviceTierLabel =
    SERVICE_TIER_LABELS[contract.service_tier] ?? contract.service_tier;

  const statusInfo = CONTRACT_STATUS_MAP[contract.status] ?? {
    label: contract.status,
    variant: "secondary" as const,
  };

  const formattedSignedDate = contract.signed_date
    ? formatDateBR(contract.signed_date, {
        day: "2-digit",
        month: "short",
        year: "numeric",
      })
    : "Não assinado";

  return (
    <SectionCard
      icon={FileSignature}
      title="Contrato de Assessoria"
      description="Honorários e escopo de atendimento acordados."
      headerAction={
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={statusInfo.variant} className="text-xs">
            {statusInfo.label}
          </Badge>
          {onViewContracts ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={onViewContracts}
              className="h-8 gap-1 text-xs"
            >
              Ver contratos
              <ArrowRight className="size-3.5" aria-hidden="true" />
            </Button>
          ) : null}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onEditContract}
            className="h-8 gap-1 text-xs"
            title="Editar contrato de assessoria"
          >
            <Pencil className="size-3.5" aria-hidden="true" />
            Editar
          </Button>
        </div>
      }
    >
      <div className="grid grid-cols-2 gap-4">
        <div>
          <span className="flex items-center gap-1.5 text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
            <Layers className="size-3" aria-hidden="true" /> Escopo
          </span>
          <p className="mt-1 text-sm font-semibold text-foreground">
            {serviceTierLabel}
          </p>
        </div>

        <div>
          <span className="flex items-center gap-1.5 text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
            Honorários
          </span>
          <p className="mt-1 font-mono text-sm font-bold text-foreground">
            {formatCurrencyBRCompact(contract.effective_amount)}
          </p>
        </div>

        <div>
          <span className="flex items-center gap-1.5 text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
            <Hash className="size-3" aria-hidden="true" /> Parcelas
          </span>
          <p className="mt-1 text-sm font-medium text-foreground">
            {contract.installments_count}{" "}
            {contract.installments_count === 1 ? "parcela" : "parcelas"}
          </p>
        </div>

        <div>
          <span className="flex items-center gap-1.5 text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
            <Calendar className="size-3" aria-hidden="true" /> Assinatura
          </span>
          <p className="mt-1 text-sm font-medium text-foreground">
            {formattedSignedDate}
          </p>
        </div>
      </div>
    </SectionCard>
  );
});
