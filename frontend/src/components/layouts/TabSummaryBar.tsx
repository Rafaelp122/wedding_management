import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

export type TabSummaryTone = "default" | "warning" | "destructive";

export interface TabSummaryItem {
  id: string;
  label: string;
  value: ReactNode;
  subtitle?: string;
  progress?: number;
  tone?: TabSummaryTone;
  icon?: LucideIcon;
}

export interface TabSummaryBarProps {
  items: TabSummaryItem[];
  actions?: ReactNode;
  mobileJumpLinks?: ReactNode;
  className?: string;
}

const TONE_VALUE_CLASSES: Record<TabSummaryTone, string> = {
  default: "text-foreground",
  warning: "text-amber-700 dark:text-amber-400",
  destructive: "text-destructive",
};

const TONE_ICON_CLASSES: Record<TabSummaryTone, string> = {
  default: "bg-primary/10 text-primary",
  warning: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  destructive: "bg-destructive/10 text-destructive",
};

/**
 * Faixa horizontal compacta de KPIs e ações rápidas para abas de detalhe.
 * Puramente apresentacional (ADR-024).
 */
export function TabSummaryBar({
  items,
  actions,
  mobileJumpLinks,
  className,
}: TabSummaryBarProps) {
  return (
    <div
      className={cn(
        "bg-card rounded-xl border border-border shadow-soft p-4 sm:p-5 space-y-4",
        className,
      )}
    >
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div
          className={cn(
            "grid gap-4 flex-1 min-w-0",
            items.length >= 4
              ? "grid-cols-2 sm:grid-cols-4"
              : items.length === 3
                ? "grid-cols-2 sm:grid-cols-3"
                : "grid-cols-2",
          )}
        >
          {items.map((item, idx) => {
            const tone = item.tone ?? "default";
            const Icon = item.icon;
            const spansFullOnMobile = items.length === 3 && idx === 0;

            return (
              <div
                key={item.id}
                className={cn(
                  "flex flex-col gap-1.5 min-w-0",
                  spansFullOnMobile && "col-span-2 sm:col-span-1",
                )}
              >
                <div className="flex items-center gap-2 min-w-0">
                  {Icon ? (
                    <span
                      className={cn(
                        "inline-flex size-6 items-center justify-center rounded-md shrink-0",
                        TONE_ICON_CLASSES[tone],
                      )}
                    >
                      <Icon className="size-3.5" aria-hidden="true" />
                    </span>
                  ) : null}
                  <span className="text-xs font-medium text-muted-foreground truncate">
                    {item.label}
                  </span>
                </div>
                <div className="flex items-baseline gap-2 min-w-0">
                  <span
                    className={cn(
                      "text-xl font-bold font-mono tracking-tight leading-none",
                      TONE_VALUE_CLASSES[tone],
                    )}
                  >
                    {item.value}
                  </span>
                  {item.subtitle ? (
                    <span className="text-xs text-muted-foreground truncate">
                      {item.subtitle}
                    </span>
                  ) : null}
                </div>
                {item.progress !== undefined ? (
                  <Progress
                    value={Math.min(100, Math.max(0, item.progress))}
                    className="h-1.5"
                    aria-label={`${item.label}: ${Math.round(Math.min(100, Math.max(0, item.progress)))}%`}
                  />
                ) : null}
              </div>
            );
          })}
        </div>

        {actions ? (
          <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center sm:justify-end shrink-0">
            {actions}
          </div>
        ) : null}
      </div>

      {mobileJumpLinks ? (
        <div className="flex items-center gap-2 pt-3 border-t border-border lg:hidden">
          {mobileJumpLinks}
        </div>
      ) : null}
    </div>
  );
}
