import { lazy, Suspense } from "react";
import {
  LayoutDashboard,
  ClipboardList,
  Wallet,
  FileText,
  Package,
} from "lucide-react";
import { useSearchParams } from "react-router-dom";

import type { WeddingOut } from "@/api/generated/v1/models/weddingOut";
import type { WeddingDashboardOut } from "@/api/generated/v1/models/weddingDashboardOut";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import { WeddingOverview } from "./WeddingOverview";

const WeddingFinancesView = lazy(() =>
  import("@/features/finances/components/FinancesView").then((m) => ({
    default: m.WeddingFinancesView,
  })),
);

const WeddingContractsTab = lazy(() =>
  import("@/features/contracts/components/WeddingContractsTab").then((m) => ({
    default: m.WeddingContractsTab,
  })),
);

const WeddingLogisticsTab = lazy(() =>
  import("@/features/logistics/components/WeddingLogisticsTab").then((m) => ({
    default: m.WeddingLogisticsTab,
  })),
);

const WeddingPlanningTab = lazy(() =>
  import("@/features/scheduler/components/planning/PlanningView").then((m) => ({
    default: m.WeddingPlanningTab,
  })),
);

const VALID_TABS = new Set([
  "general",
  "planning",
  "finances",
  "contracts",
  "logistics",
]);

function TabLoadingFallback() {
  return (
    <div className="space-y-4" aria-label="Carregando conteúdo da aba">
      <Skeleton className="h-24 w-full rounded-xl" />
      <Skeleton className="h-72 w-full rounded-xl" />
    </div>
  );
}

interface WeddingDetailTabsProps {
  wedding: WeddingOut;
  overview?: WeddingDashboardOut | null;
  onEditContract?: () => void;
}

const TAB_TRIGGER_CLASS =
  "relative rounded-none border-b-2 border-transparent bg-transparent px-0 py-3 text-sm font-medium text-muted-foreground shadow-none transition-all data-[state=active]:border-b-primary data-[state=active]:text-primary data-[state=active]:font-semibold data-[state=active]:shadow-none cursor-pointer flex items-center whitespace-nowrap shrink-0";

export function WeddingDetailTabs({
  wedding,
  overview,
  onEditContract,
}: WeddingDetailTabsProps) {
  const [searchParams, setSearchParams] = useSearchParams();

  const tabParam = searchParams.get("tab");
  const hasContractParam = searchParams.has("contract_id");
  const activeTab = (() => {
    // Mantém compatibilidade com links legados ?tab=logistics&contract_id=...
    if (tabParam === "logistics" && hasContractParam) return "contracts";
    if (tabParam && VALID_TABS.has(tabParam)) return tabParam;
    if (searchParams.has("expense_id")) return "finances";
    if (hasContractParam) return "contracts";
    if (searchParams.has("task_id")) return "planning";
    return "general";
  })();

  const handleTabChange = (
    value: string,
    deepLink?: { key: "expense_id" | "contract_id" | "task_id"; value: string },
  ) => {
    setSearchParams(
      (prev) => {
        prev.set("tab", value);
        prev.delete("subtab");
        prev.delete("expense_id");
        prev.delete("contract_id");
        prev.delete("task_id");
        if (deepLink) {
          prev.set(deepLink.key, deepLink.value);
        }
        return prev;
      },
      { replace: true },
    );
  };

  return (
    <Tabs value={activeTab} onValueChange={handleTabChange} className="space-y-4">
      <TabsList className="w-full justify-start overflow-x-auto border-b bg-transparent p-0 h-auto gap-4 sm:gap-8 rounded-none no-scrollbar">
        <TabsTrigger value="general" className={TAB_TRIGGER_CLASS}>
          <LayoutDashboard className="mr-2 h-4 w-4 shrink-0" />
          Visão Geral
        </TabsTrigger>
        <TabsTrigger value="planning" className={TAB_TRIGGER_CLASS}>
          <ClipboardList className="mr-2 h-4 w-4 shrink-0" />
          Planejamento
        </TabsTrigger>
        <TabsTrigger value="finances" className={TAB_TRIGGER_CLASS}>
          <Wallet className="mr-2 h-4 w-4 shrink-0" />
          Finanças
        </TabsTrigger>
        <TabsTrigger value="contracts" className={TAB_TRIGGER_CLASS}>
          <FileText className="mr-2 h-4 w-4 shrink-0" />
          Contratos
        </TabsTrigger>
        <TabsTrigger value="logistics" className={TAB_TRIGGER_CLASS}>
          <Package className="mr-2 h-4 w-4 shrink-0" />
          Logística
        </TabsTrigger>
      </TabsList>

      <TabsContent value="general" className="space-y-4 pt-4">
        <WeddingOverview
          wedding={wedding}
          overview={overview}
          onEditContract={onEditContract}
          onNavigateToPlanning={(taskUuid) =>
            handleTabChange(
              "planning",
              taskUuid ? { key: "task_id", value: taskUuid } : undefined,
            )
          }
          onNavigateToFinances={(expenseUuid) =>
            handleTabChange(
              "finances",
              expenseUuid ? { key: "expense_id", value: expenseUuid } : undefined,
            )
          }
          onNavigateToContracts={() => handleTabChange("contracts")}
          onNavigateToLogistics={() => handleTabChange("logistics")}
        />
      </TabsContent>

      <TabsContent value="planning" className="space-y-4 pt-4">
        <Suspense fallback={<TabLoadingFallback />}>
          <WeddingPlanningTab weddingUuid={wedding.uuid} />
        </Suspense>
      </TabsContent>

      <TabsContent value="finances" className="space-y-4 pt-4">
        <Suspense fallback={<TabLoadingFallback />}>
          <WeddingFinancesView weddingUuid={wedding.uuid} />
        </Suspense>
      </TabsContent>

      <TabsContent value="contracts" className="space-y-4 pt-4">
        <Suspense fallback={<TabLoadingFallback />}>
          <WeddingContractsTab
            weddingUuid={wedding.uuid}
            onNavigateToFinances={(expenseUuid) =>
              handleTabChange(
                "finances",
                expenseUuid ? { key: "expense_id", value: expenseUuid } : undefined,
              )
            }
          />
        </Suspense>
      </TabsContent>

      <TabsContent value="logistics" className="space-y-4 pt-4">
        <Suspense fallback={<TabLoadingFallback />}>
          <WeddingLogisticsTab weddingUuid={wedding.uuid} />
        </Suspense>
      </TabsContent>
    </Tabs>
  );
}
