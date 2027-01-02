import { WeddingStatusEnum } from "@/api/generated/v1/models/weddingStatusEnum";

type WeddingStatusBadgeVariant = "default" | "secondary" | "destructive" | "outline";

interface WeddingStatusInfo {
  label: string;
  variant: WeddingStatusBadgeVariant;
}

interface WeddingStatusBadgeStyle {
  className: string;
  dotClassName?: string;
  icon?: "check";
}

const DEFAULT_WEDDING_STATUS = WeddingStatusEnum.IN_PROGRESS;

const WEDDING_STATUS_INFO: Record<WeddingStatusEnum, WeddingStatusInfo> = {
  [WeddingStatusEnum.PROPOSAL]: { label: "Proposta", variant: "outline" },
  [WeddingStatusEnum.PLANNING]: { label: "Planejamento", variant: "default" },
  [WeddingStatusEnum.IN_PROGRESS]: { label: "Em Andamento", variant: "default" },
  [WeddingStatusEnum.COMPLETED]: { label: "Concluído", variant: "secondary" },
  [WeddingStatusEnum.CANCELED]: { label: "Cancelado", variant: "destructive" },
};

const WEDDING_STATUS_BADGE_STYLES: Record<WeddingStatusEnum, WeddingStatusBadgeStyle> = {
  [WeddingStatusEnum.PROPOSAL]: {
    className:
      "bg-info-subtle text-info-subtle-foreground border-info/25",
    dotClassName: "bg-info",
  },
  [WeddingStatusEnum.PLANNING]: {
    className:
      "bg-primary/10 text-primary border-primary/25",
    dotClassName: "bg-primary",
  },
  [WeddingStatusEnum.IN_PROGRESS]: {
    className:
      "bg-warning-subtle text-warning-subtle-foreground border-warning/25",
    dotClassName: "bg-warning",
  },
  [WeddingStatusEnum.COMPLETED]: {
    className:
      "bg-success-subtle text-success-subtle-foreground border-success/25",
    icon: "check",
  },
  [WeddingStatusEnum.CANCELED]: {
    className:
      "bg-destructive-subtle text-destructive-subtle-foreground border-destructive/25",
    dotClassName: "bg-destructive",
  },
};

/**
 * Retorna as informações do status do casamento (label e variante do badge).
 *
 * @param {WeddingStatusEnum} [status] O status do casamento.
 * @return {WeddingStatusInfo} Um objeto contendo a label e a variante do badge correspondente.
 */
export function getWeddingStatusInfo(status?: WeddingStatusEnum): WeddingStatusInfo {
  if (!status) {
    return WEDDING_STATUS_INFO[DEFAULT_WEDDING_STATUS];
  }
  return WEDDING_STATUS_INFO[status] ?? WEDDING_STATUS_INFO[DEFAULT_WEDDING_STATUS];
}

/**
 * Retorna o rótulo legível (label) associado ao status do casamento.
 *
 * @param {WeddingStatusEnum} [status] O status do casamento.
 * @return {string} A label legível correspondente ao status.
 */
export function getWeddingStatusLabel(status?: WeddingStatusEnum): string {
  return getWeddingStatusInfo(status).label;
}

/**
 * Retorna o estilo CSS (classes do Tailwind e ícone/indicador) para o badge de status.
 *
 * @param {WeddingStatusEnum} [status] O status do casamento.
 * @return {WeddingStatusBadgeStyle} O estilo CSS correspondente ao status.
 */
export function getWeddingStatusBadgeStyle(status?: WeddingStatusEnum): WeddingStatusBadgeStyle {
  if (!status) {
    return WEDDING_STATUS_BADGE_STYLES[DEFAULT_WEDDING_STATUS];
  }
  return WEDDING_STATUS_BADGE_STYLES[status] ?? WEDDING_STATUS_BADGE_STYLES[DEFAULT_WEDDING_STATUS];
}

export type WeddingStatusFilter = "all" | WeddingStatusEnum;

/**
 * Calcula a porcentagem de conclusão de uma lista de tarefas.
 *
 * @param {number} completed O número de tarefas concluídas.
 * @param {number} total O número total de tarefas.
 * @return {number} A porcentagem arredondada de tarefas concluídas.
 */
export function calculateChecklistPercentage(completed: number, total: number): number {
  if (total <= 0) return 0;
  return Math.round((completed / total) * 100);
}
