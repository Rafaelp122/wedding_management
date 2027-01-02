import { lazy, Suspense } from "react";
import { Calendar, Heart } from "lucide-react";

import type { WeddingLookupOut } from "@/api/generated/v1/models/weddingLookupOut";
import type { DashboardSummaryOut } from "@/api/generated/v1/models/dashboardSummaryOut";
import { StatsCards } from "@/features/dashboard/components/StatsCards";
import { CriticalWeddings } from "@/features/dashboard/components/CriticalWeddings";
import { DashboardOperations } from "@/features/dashboard/components/DashboardOperations";
import { UpcomingAppointments } from "@/features/dashboard/components/UpcomingAppointments";
import { UpcomingInstallments } from "@/features/dashboard/components/UpcomingInstallments";
import { PageContainer } from "@/components/layouts";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const WeddingMonthlyChart = lazy(() =>
  import("@/features/dashboard/components/WeddingMonthlyChart").then((m) => ({
    default: m.WeddingMonthlyChart,
  })),
);

interface DashboardPageViewProps {
  greeting: string;
  formattedDate: string;
  firstName: string | undefined;
  selectedYear: number;
  setSelectedYear: (year: number) => void;
  isLoadingLookup: boolean;
  weddingsArray: WeddingLookupOut[];
  summary: DashboardSummaryOut | undefined;
  onNavigateToWedding: (weddingUuid: string, tab?: string) => void;
}

/**
 * View do Dashboard executivo (portfólio da assessoria).
 * O seletor de casamento atua exclusivamente como atalho para `/weddings/:uuid`.
 */
export function DashboardPageView({
  greeting,
  formattedDate,
  firstName,
  selectedYear,
  setSelectedYear,
  isLoadingLookup,
  weddingsArray,
  summary,
  onNavigateToWedding,
}: DashboardPageViewProps) {
  return (
    <div className="flex-1 overflow-auto min-h-screen">
      <PageContainer>
        {/* Saudação + Atalho rápido para casamento */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
              {greeting}{firstName ? `, ${firstName}` : ""}
            </h1>
            <p className="text-muted-foreground mt-1">
              Aqui está o panorama financeiro e de eventos para hoje.
            </p>
          </div>

          <div className="flex items-center gap-3">
            {isLoadingLookup ? (
              <Skeleton className="h-10 w-52 rounded-lg" />
            ) : (
              <Select
                value=""
                onValueChange={(uuid) => {
                  if (uuid) onNavigateToWedding(uuid);
                }}
              >
                <SelectTrigger
                  id="wedding-filter"
                  aria-label="Abrir casamento"
                  className="w-52 bg-card border-border shadow-soft text-sm font-medium text-foreground"
                >
                  <div className="flex items-center gap-2 truncate">
                    <Heart className="size-3.5 text-primary shrink-0" aria-hidden="true" />
                    <SelectValue placeholder="Abrir casamento…" />
                  </div>
                </SelectTrigger>
                <SelectContent>
                  {weddingsArray.map((wedding) => (
                    <SelectItem key={wedding.uuid} value={wedding.uuid}>
                      {wedding.bride_name} &amp; {wedding.groom_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}

            <div className="hidden sm:flex items-center gap-2 text-sm text-muted-foreground bg-card px-4 py-2 rounded-lg border border-border shadow-soft font-medium shrink-0">
              <Calendar className="size-4 text-primary" aria-hidden="true" />
              {formattedDate}
            </div>
          </div>
        </div>

        {/* KPIs Globais da Assessoria */}
        {isLoadingLookup ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {[...Array(4)].map((_, i) => (
              <Skeleton key={i} className="h-32 w-full rounded-xl shadow-soft" />
            ))}
          </div>
        ) : (
          <StatsCards summary={summary} />
        )}

        {/* Casamentos Críticos */}
        <CriticalWeddings weddings={summary?.critical_weddings ?? []} />

        {/* Gráfico Mensal (2/3) + Agenda Geral (1/3) */}
        {isLoadingLookup ? (
          <div className="grid gap-6 lg:grid-cols-3">
            <Skeleton className="h-80 lg:col-span-2 rounded-xl shadow-soft" />
            <Skeleton className="h-80 rounded-xl shadow-soft" />
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-3">
            <Suspense
              fallback={
                <Skeleton className="h-80 lg:col-span-2 rounded-xl shadow-soft" />
              }
            >
              <WeddingMonthlyChart
                selectedYear={selectedYear}
                onYearChange={setSelectedYear}
              />
            </Suspense>
            <UpcomingAppointments />
          </div>
        )}

        <UpcomingInstallments />

        <div className="grid gap-6">
          <DashboardOperations />
        </div>
      </PageContainer>
    </div>
  );
}
