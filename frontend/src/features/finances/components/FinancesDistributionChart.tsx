import {
  Bar,
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { memo, useMemo } from "react";
import { BarChart as BarChartIcon } from "lucide-react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { formatCurrencyBR, formatCurrencyBRCompact, parseDecimal } from "@/lib/formatters";
import type { BudgetCategoryOut } from "@/api/generated/v1/models/budgetCategoryOut";

interface WeddingFinancesDistributionChartProps {
  categories: BudgetCategoryOut[];
}

function truncateLabel(label: string, maxLength = 14): string {
  if (label.length <= maxLength) return label;
  return `${label.slice(0, maxLength - 1)}…`;
}

export const WeddingFinancesDistributionChart = memo(function WeddingFinancesDistributionChart({
  categories,
}: WeddingFinancesDistributionChartProps) {
  const chartData = useMemo(
    () =>
      categories.map((cat) => ({
        name: cat.name,
        estimado: parseDecimal(cat.allocated_budget),
        real: parseDecimal(cat.total_spent),
      })),
    [categories],
  );

  return (
    <Card className="border-border shadow-soft bg-card">
      <CardHeader>
        <CardTitle className="text-base font-semibold flex items-center gap-2 text-foreground">
          <BarChartIcon className="size-4.5 text-primary" />
          Distribuição por Categoria
        </CardTitle>
        <CardDescription>
          Comparativo entre valores estimados e gastos reais
        </CardDescription>
      </CardHeader>
      <CardContent className="h-80 pt-4">
        {chartData.length === 0 ? (
          <div className="h-full flex items-center justify-center text-sm text-muted-foreground">
            Nenhuma categoria cadastrada para exibir no gráfico.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={chartData}
              margin={{ top: 4, right: 8, left: 0, bottom: 0 }}
            >
              <CartesianGrid
                strokeDasharray="3 3"
                vertical={false}
                stroke="var(--border)"
              />
              <XAxis
                dataKey="name"
                axisLine={false}
                tickLine={false}
                tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                tickFormatter={(value: string) => truncateLabel(String(value))}
                dy={8}
              />
              <YAxis
                axisLine={false}
                tickLine={false}
                width={64}
                tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                tickFormatter={(value: number) => formatCurrencyBRCompact(Number(value), 0)}
              />
              <Tooltip
                cursor={{ fill: "var(--muted)", opacity: 0.35 }}
                formatter={(value, name) => [
                  `R$ ${formatCurrencyBR(Number(value ?? 0))}`,
                  String(name ?? ""),
                ]}
                contentStyle={{
                  borderRadius: "8px",
                  border: "1px solid var(--border)",
                  backgroundColor: "var(--popover)",
                  color: "var(--popover-foreground)",
                }}
                labelStyle={{ color: "var(--foreground)", fontWeight: 600 }}
              />
              <Legend iconType="circle" wrapperStyle={{ paddingTop: "16px" }} />
              <Bar
                dataKey="estimado"
                fill="var(--secondary)"
                stroke="var(--primary)"
                strokeOpacity={0.35}
                radius={[4, 4, 0, 0]}
                name="Estimado"
              />
              <Bar
                dataKey="real"
                fill="var(--primary)"
                radius={[4, 4, 0, 0]}
                name="Realizado"
              />
            </BarChart>
          </ResponsiveContainer>
        )}
      </CardContent>
    </Card>
  );
});
