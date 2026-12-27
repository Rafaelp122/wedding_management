import { PiggyBank, TrendingUp, TrendingDown, Minus } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ProgressBar } from "@/features/dashboard/components/ProgressBar";
import { formatCurrencyBR } from "@/lib/formatters";
import type { WeddingDashboardCategoryOut } from "@/api/generated/v1/models/weddingDashboardCategoryOut";

interface WeddingBudgetBreakdownProps {
  categories: WeddingDashboardCategoryOut[];
  isLoading?: boolean;
  totalAllocated?: string | number;
  totalSpent?: string | number;
  total_allocated?: string;
  total_spent?: string;
}

function CategoryBar({ category }: { category: WeddingDashboardCategoryOut }) {
  const isOver = category.percentage > 100;
  const isDanger = category.percentage >= 90;
  const isWarning = category.percentage >= 70 && category.percentage < 90;

  const textColor = isOver || isDanger
    ? "text-destructive"
    : isWarning
      ? "text-amber-600 dark:text-amber-400"
      : "text-zinc-900 dark:text-zinc-100";

  const TrendIcon = isOver
    ? TrendingUp
    : isDanger
      ? TrendingUp
      : isWarning
        ? Minus
        : TrendingDown;

  const trendColor = isOver || isDanger
    ? "text-destructive"
    : isWarning
      ? "text-amber-500"
      : "text-success";

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-sm">
        <div className="flex items-center gap-1.5 min-w-0">
          <TrendIcon className={`w-3.5 h-3.5 shrink-0 ${trendColor}`} />
          <span className="font-medium text-zinc-800 dark:text-zinc-200 truncate">
            {category.name}
          </span>
        </div>
        <div className="flex items-center gap-3 shrink-0 ml-2 text-xs">
          <span className="text-zinc-500 dark:text-zinc-400">
            {formatCurrencyBR(Number(category.spent))} / {formatCurrencyBR(Number(category.allocated))}
          </span>
          <span className={`font-bold tabular-nums w-10 text-right ${textColor}`}>
            {isOver ? `+${(category.percentage - 100).toFixed(0)}%` : `${category.percentage.toFixed(0)}%`}
          </span>
        </div>
      </div>
      <ProgressBar percentage={category.percentage} barClassName="h-1.5" />
    </div>
  );
}

export function WeddingBudgetBreakdown({
  categories,
  isLoading,
  totalAllocated,
  totalSpent,
  total_allocated,
  total_spent,
}: WeddingBudgetBreakdownProps) {
  if (isLoading) {
    return (
      <Card className="bg-card shadow-soft border-zinc-200 dark:border-zinc-800 flex flex-col h-full">
        <CardHeader className="pb-4 border-b border-zinc-100 dark:border-zinc-800/50">
          <CardTitle className="text-base font-semibold text-zinc-900 dark:text-white flex items-center gap-2">
            <PiggyBank className="w-4 h-4 text-aura-500" />
            Orçamento por Categoria
          </CardTitle>
        </CardHeader>
        <CardContent className="p-6 space-y-5 flex-1 overflow-y-auto">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="space-y-1.5 animate-pulse">
              <div className="flex justify-between">
                <div className="h-4 w-32 bg-zinc-200 dark:bg-zinc-700 rounded" />
                <div className="h-4 w-24 bg-zinc-200 dark:bg-zinc-700 rounded" />
              </div>
              <div className="h-1.5 w-full bg-zinc-100 dark:bg-zinc-800 rounded-full" />
            </div>
          ))}
        </CardContent>
      </Card>
    );
  }

  if (!categories || categories.length === 0) {
    return (
      <Card className="bg-card shadow-soft border-zinc-200 dark:border-zinc-800 flex flex-col h-full">
        <CardHeader className="pb-4 border-b border-zinc-100 dark:border-zinc-800/50">
          <CardTitle className="text-base font-semibold text-zinc-900 dark:text-white flex items-center gap-2">
            <PiggyBank className="w-4 h-4 text-aura-500" />
            Orçamento por Categoria
          </CardTitle>
        </CardHeader>
        <CardContent className="p-6 flex flex-col items-center justify-center text-center py-10 flex-1">
          <PiggyBank className="w-8 h-8 text-zinc-300 dark:text-zinc-600 mb-3" />
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Nenhuma categoria de orçamento cadastrada.
          </p>
        </CardContent>
      </Card>
    );
  }

  // Sort by percentage desc to show most spent categories first
  const sorted = [...categories].sort((a, b) => b.percentage - a.percentage);

  const allocatedStr = String(totalAllocated ?? total_allocated ?? "0");
  const spentStr = String(totalSpent ?? total_spent ?? "0");
  const totalAllocatedNum = Number(allocatedStr) || 0;
  const totalSpentNum = Number(spentStr) || 0;
  const totalPct = totalAllocatedNum > 0
    ? Math.round((totalSpentNum / totalAllocatedNum) * 100)
    : 0;

  return (
    <Card className="bg-card shadow-soft border-zinc-200 dark:border-zinc-800 flex flex-col h-full">
      <CardHeader className="pb-4 border-b border-zinc-100 dark:border-zinc-800/50">
        <div className="flex items-center justify-between">
          <CardTitle className="text-base font-semibold text-zinc-900 dark:text-white flex items-center gap-2">
            <PiggyBank className="w-4 h-4 text-aura-500" />
            Orçamento por Categoria
          </CardTitle>
          <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-500 dark:text-zinc-400">
            <span>{formatCurrencyBR(totalSpentNum)}</span>
            <span>/</span>
            <span className="text-zinc-700 dark:text-zinc-300">{formatCurrencyBR(totalAllocatedNum)}</span>
            <span
              className={`ml-1 font-bold ${
                totalPct >= 90
                  ? "text-destructive"
                  : totalPct >= 70
                    ? "text-amber-500"
                    : "text-success"
              }`}
            >
              ({totalPct}%)
            </span>
          </div>
        </div>
      </CardHeader>
      <CardContent className="p-6 space-y-5 flex-1 overflow-y-auto">
        {sorted.map((category) => (
          <CategoryBar key={category.uuid ?? category.name} category={category} />
        ))}
      </CardContent>
    </Card>
  );
}
