import { useMemo, useState } from "react";
import { useAuthStore } from "@/stores/authStore";
import { useWeddingsLookup } from "@/api/generated/v1/endpoints/weddings/weddings";
import { useDashboardSummary } from "@/api/generated/v1/endpoints/dashboard/dashboard";

/**
 * Hook que encapsula as queries globais do dashboard de portfólio da assessoria.
 * Centraliza lookup de casamentos (atalho de navegação), resumo consolidado,
 * seleção de ano e valores derivados de saudação/data.
 */
export function useDashboardData() {
  const firstName = useAuthStore((s) => s.user?.first_name ?? "");
  const [selectedYear, setSelectedYear] = useState(new Date().getFullYear());

  const {
    data: lookupData,
    isLoading: isLoadingLookup,
    error: lookupError,
  } = useWeddingsLookup();

  const { data: summaryData } = useDashboardSummary();

  const weddingsArray = lookupData?.data ?? [];
  const summary = summaryData?.data;

  const greeting = useMemo(() => {
    const hour = new Date().getHours();
    if (hour < 12) return "Bom dia";
    if (hour < 18) return "Boa tarde";
    return "Boa noite";
  }, []);

  const formattedDate = useMemo(
    () =>
      new Date().toLocaleDateString("pt-BR", {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric",
      }),
    [],
  );

  return {
    greeting,
    formattedDate,
    firstName,
    selectedYear,
    setSelectedYear,
    isLoadingLookup,
    lookupError,
    weddingsArray,
    summary,
  } as const;
}
