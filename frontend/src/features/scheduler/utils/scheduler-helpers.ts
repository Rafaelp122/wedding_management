import type { SchedulerSummaryOut } from "@/api/generated/v1/models/schedulerSummaryOut";

export interface SchedulerSummary {
  total: number;
  upcoming: number;
  withReminder: number;
}

/**
 * Converte o resumo estatístico retornado pela API no formato consumido pelos componentes visuais.
 */
export function mapSchedulerSummary(
  summary?: SchedulerSummaryOut | null,
): SchedulerSummary {
  return {
    total: summary?.total ?? 0,
    upcoming: summary?.upcoming_7_days ?? 0,
    withReminder: summary?.with_reminder ?? 0,
  };
}

/**
 * Formata a antecedência do lembrete em linguagem legível (ex.: "30 min antes", "2h antes", "1 dia antes").
 */
export function formatReminderDuration(minutes: number): string {
  if (minutes <= 0) {
    return "No horário";
  }
  if (minutes % 1440 === 0) {
    const days = minutes / 1440;
    return days === 1 ? "1 dia antes" : `${days} dias antes`;
  }
  if (minutes >= 60) {
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    return rest === 0 ? `${hours}h antes` : `${hours}h ${rest}min antes`;
  }
  return `${minutes} min antes`;
}
