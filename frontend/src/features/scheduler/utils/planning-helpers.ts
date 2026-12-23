import type { PlanningSummaryOut } from "@/api/generated/v1/models/planningSummaryOut";
import { EVENT_LABELS, RECURRENCE_OPTIONS } from "../constants";

export type TaskFilter = "all" | "pending" | "overdue" | "completed";
export type EventTypeFilter = "all" | string;

export interface PlanningMetrics {
  completedCount: number;
  totalCount: number;
  progressPercentage: number;
  overdueCount: number;
  pendingCount: number;
  upcomingEventsCount: number;
}

export interface TaskChipCounts {
  all: number;
  pending: number;
  overdue: number;
  completed: number;
}

export const PRIORITY_LABELS: Record<string, string> = {
  LOW: "Baixa",
  MEDIUM: "Média",
  HIGH: "Alta",
  URGENT: "Urgente",
};

export const PRIORITY_BADGE_CLASSES: Record<string, string> = {
  LOW: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300",
  MEDIUM: "bg-sky-100 text-sky-800 border-sky-200 dark:bg-sky-950 dark:text-sky-200",
  HIGH: "bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950 dark:text-amber-200",
  URGENT: "bg-rose-100 text-rose-800 border-rose-200 dark:bg-rose-950 dark:text-rose-200",
};

export const EVENT_DOT_CLASSES: Record<string, string> = {
  reuniao: "bg-blue-500",
  pagamento: "bg-emerald-500",
  visita: "bg-violet-500",
  degustacao: "bg-orange-500",
  outro: "bg-slate-400",
};

export const EVENT_BADGE_CLASSES: Record<string, string> = {
  reuniao: "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/60 dark:text-blue-200",
  pagamento: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200",
  visita: "bg-violet-50 text-violet-700 border-violet-200 dark:bg-violet-950/60 dark:text-violet-200",
  degustacao: "bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-950/60 dark:text-orange-200",
  outro: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300",
};

/**
 * Mapeia o resumo agregado retornado pelo backend para as métricas e chips
 * exibidos na aba de Planejamento.
 */
export function buildPlanningMetricsFromSummary(
  summary?: PlanningSummaryOut | null,
): { metrics: PlanningMetrics; chipCounts: TaskChipCounts; eventsTotalCount: number } {
  const totalCount = summary?.tasks_total ?? 0;
  const completedCount = summary?.tasks_completed ?? 0;
  const pendingCount = summary?.tasks_pending ?? 0;
  const overdueCount = summary?.tasks_overdue ?? 0;
  const eventsTotalCount = summary?.events_total ?? 0;
  const upcomingEventsCount = summary?.events_upcoming ?? 0;
  const progressPercentage =
    totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;

  return {
    metrics: {
      completedCount,
      totalCount,
      progressPercentage,
      overdueCount,
      pendingCount,
      upcomingEventsCount,
    },
    chipCounts: {
      all: totalCount,
      pending: pendingCount,
      overdue: overdueCount,
      completed: completedCount,
    },
    eventsTotalCount,
  };
}

/**
 * Retorna o rótulo amigável em PT-BR do tipo de evento.
 */
export function getEventTypeLabel(eventType: string): string {
  const normalized = (eventType ?? "").toLowerCase();
  return EVENT_LABELS[normalized] ?? eventType;
}

/**
 * Retorna o rótulo amigável da regra de recorrência.
 */
export function getRecurrenceLabel(rule?: string | null): string {
  if (!rule || rule === "none") {
    return "Nenhuma";
  }
  const match = RECURRENCE_OPTIONS.find((opt) => opt.value === rule);
  return match?.label ?? rule;
}

/**
 * Formata intervalo compacto de data e hora para cards do cronograma.
 * Exemplo: "20 Set · 14:00–15:00" ou "20 Set · 14:00".
 */
export function formatEventRange(
  startTime: string,
  endTime?: string | null,
): string {
  const start = new Date(startTime);
  if (Number.isNaN(start.getTime())) {
    return startTime;
  }

  const datePart = start
    .toLocaleDateString("pt-BR", { day: "2-digit", month: "short" })
    .replace(".", "");
  const startClock = start.toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });

  if (!endTime) {
    return `${datePart} · ${startClock}`;
  }

  const end = new Date(endTime);
  if (Number.isNaN(end.getTime())) {
    return `${datePart} · ${startClock}`;
  }

  const endClock = end.toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });
  const isSameDay =
    start.getFullYear() === end.getFullYear() &&
    start.getMonth() === end.getMonth() &&
    start.getDate() === end.getDate();

  if (isSameDay) {
    return `${datePart} · ${startClock}–${endClock}`;
  }

  const endDatePart = end
    .toLocaleDateString("pt-BR", { day: "2-digit", month: "short" })
    .replace(".", "");
  return `${datePart} ${startClock} – ${endDatePart} ${endClock}`;
}
