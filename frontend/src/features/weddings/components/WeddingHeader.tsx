import { memo, type ReactNode } from "react";
import {
  Calendar,
  Check,
  CheckCircle2,
  FileSignature,
  MapPin,
  MoreHorizontal,
  Pencil,
  RotateCcw,
  Sparkles,
  Users,
  XCircle,
} from "lucide-react";

import type { WeddingOut } from "@/api/generated/v1/models/weddingOut";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import {
  getWeddingStatusBadgeStyle,
  getWeddingStatusLabel,
} from "@/features/weddings/utils/wedding-status";
import { formatCurrencyBRCompact } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { TEMPLATE_MAP } from "../constants";

interface WeddingHeaderProps {
  wedding: WeddingOut;
  displayDate: string;
  checklistPercentage: number;
  isLoadingOverview?: boolean;
  isReopening?: boolean;
  onEditClick: () => void;
  onCompleteClick?: () => void;
  onCancelClick?: () => void;
  onReopenClick?: () => void;
  onPlannerContractClick?: () => void;
  onConvertToPlanningClick?: () => void;
  extraActions?: ReactNode;
}

/**
 * Cabeçalho apresentacional (Dumb) da página de detalhe do casamento (ADR-024).
 */
export const WeddingHeader = memo(function WeddingHeader({
  wedding,
  displayDate,
  checklistPercentage,
  isLoadingOverview = false,
  isReopening = false,
  onEditClick,
  onCompleteClick,
  onCancelClick,
  onReopenClick,
  onPlannerContractClick,
  onConvertToPlanningClick,
  extraActions,
}: WeddingHeaderProps) {
  const templateLabel = wedding.template
    ? (TEMPLATE_MAP[wedding.template] ?? wedding.template)
    : null;
  const statusStyle = getWeddingStatusBadgeStyle(wedding.status);
  const statusLabel = getWeddingStatusLabel(wedding.status);

  const budgetLabel = (() => {
    if (
      wedding.total_budget === undefined ||
      wedding.total_budget === null ||
      wedding.total_budget === ""
    ) {
      return "R$ —";
    }
    const parsed =
      typeof wedding.total_budget === "number"
        ? wedding.total_budget
        : Number.parseFloat(wedding.total_budget);
    return Number.isNaN(parsed) ? "R$ —" : formatCurrencyBRCompact(parsed);
  })();

  const canComplete = Boolean(wedding.can_complete);
  const canReopen =
    wedding.status === "CANCELED" ||
    (wedding.allowed_transitions?.includes("IN_PROGRESS") ?? false);
  const showContractAction =
    (wedding.status === "PROPOSAL" || wedding.status === "PLANNING") &&
    Boolean(onPlannerContractClick);
  const showCancelAction =
    (wedding.status === "IN_PROGRESS" || wedding.status === "PLANNING") &&
    Boolean(onCancelClick);
  const showSecondaryReopen =
    canReopen && wedding.status !== "CANCELED" && Boolean(onReopenClick);

  return (
    <div className="bg-card p-5 rounded-xl border border-border shadow-soft">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex flex-col gap-2 min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-display text-xl sm:text-2xl font-bold text-foreground tracking-tight">
              {wedding.groom_name} &amp; {wedding.bride_name}
            </h1>
            {templateLabel ? (
              <span className="bg-muted text-muted-foreground text-xs px-2.5 py-0.5 rounded-md font-medium">
                {templateLabel}
              </span>
            ) : null}
            <span
              className={cn(
                "inline-flex items-center px-2.5 py-0.5 rounded-full border text-xs font-medium",
                statusStyle.className,
              )}
            >
              {statusStyle.icon === "check" ? (
                <Check className="size-3 mr-1" aria-hidden="true" />
              ) : statusStyle.dotClassName ? (
                <span
                  className={cn(
                    "size-1.5 rounded-full mr-1.5",
                    statusStyle.dotClassName,
                  )}
                  aria-hidden="true"
                />
              ) : null}
              {statusLabel}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground font-medium">
            <span className="flex items-center gap-1.5">
              <Calendar className="size-3.5 shrink-0" aria-hidden="true" />
              {displayDate}
            </span>
            <span className="flex items-center gap-1.5">
              <MapPin className="size-3.5 shrink-0" aria-hidden="true" />
              {wedding.location}
            </span>
            <span className="flex items-center gap-1.5">
              <Users className="size-3.5 shrink-0" aria-hidden="true" />
              {wedding.expected_guests
                ? `${wedding.expected_guests} Convidados`
                : "— Convidados"}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4 lg:gap-5 shrink-0">
          <div className="flex items-center gap-4 divide-x divide-border">
            <div>
              <span className="block text-xs font-medium text-muted-foreground">
                Orçado
              </span>
              <span className="block font-mono tabular-nums text-base font-bold text-foreground whitespace-nowrap">
                {budgetLabel}
              </span>
            </div>
            <div className="pl-4 space-y-1">
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-medium text-muted-foreground">
                  Checklist
                </span>
                {isLoadingOverview ? (
                  <Skeleton className="h-3 w-8" />
                ) : (
                  <span className="font-mono tabular-nums text-xs font-semibold text-foreground">
                    {checklistPercentage}%
                  </span>
                )}
              </div>
              {isLoadingOverview ? (
                <Skeleton className="h-1.5 w-24 rounded-full" />
              ) : (
                <Progress value={checklistPercentage} className="h-1.5 w-24" />
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            {wedding.status === "PROPOSAL" && onConvertToPlanningClick ? (
              <Button
                type="button"
                size="sm"
                className="h-9 gap-1.5"
                onClick={onConvertToPlanningClick}
              >
                <Sparkles className="size-4" aria-hidden="true" />
                Efetivar Casamento
              </Button>
            ) : null}

            {wedding.status === "IN_PROGRESS" && onCompleteClick ? (
              <Button
                type="button"
                size="sm"
                variant={canComplete ? "default" : "outline"}
                className="h-9 gap-1.5"
                onClick={canComplete ? onCompleteClick : undefined}
                disabled={!canComplete}
                title={
                  canComplete
                    ? "Concluir casamento"
                    : "O casamento só pode ser concluído na data do evento ou posterior"
                }
              >
                <CheckCircle2 className="size-4" aria-hidden="true" />
                Concluir
              </Button>
            ) : null}

            {wedding.status === "CANCELED" && onReopenClick ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="h-9 gap-1.5"
                onClick={onReopenClick}
                disabled={isReopening}
              >
                <RotateCcw className="size-4" aria-hidden="true" />
                Reabrir
              </Button>
            ) : null}

            {extraActions}

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="size-9"
                  aria-label="Mais ações do casamento"
                >
                  <MoreHorizontal className="size-4" aria-hidden="true" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-52">
                <DropdownMenuItem onClick={onEditClick}>
                  <Pencil className="mr-2 size-4" aria-hidden="true" />
                  Editar dados
                </DropdownMenuItem>
                {showContractAction ? (
                  <DropdownMenuItem onClick={onPlannerContractClick}>
                    <FileSignature className="mr-2 size-4" aria-hidden="true" />
                    Contrato da Assessoria
                  </DropdownMenuItem>
                ) : null}
                {showSecondaryReopen ? (
                  <DropdownMenuItem
                    onClick={onReopenClick}
                    disabled={isReopening}
                  >
                    <RotateCcw className="mr-2 size-4" aria-hidden="true" />
                    Reabrir casamento
                  </DropdownMenuItem>
                ) : null}
                {showCancelAction ? (
                  <>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem
                      className="text-destructive focus:text-destructive"
                      onClick={onCancelClick}
                    >
                      <XCircle className="mr-2 size-4" aria-hidden="true" />
                      Cancelar casamento
                    </DropdownMenuItem>
                  </>
                ) : null}
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </div>
    </div>
  );
});
