import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

export interface EmptySectionStateProps {
  icon?: LucideIcon;
  title: string;
  description?: string;
  action?: ReactNode;
  variant?: "default" | "compact";
  className?: string;
}

/**
 * Estado vazio padronizado para listas e painéis dentro de seções/abas.
 * Puramente apresentacional (ADR-024).
 */
export function EmptySectionState({
  icon: Icon,
  title,
  description,
  action,
  variant = "default",
  className,
}: EmptySectionStateProps) {
  const isCompact = variant === "compact";

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center text-center rounded-lg border border-dashed border-border bg-muted/50",
        isCompact ? "px-4 py-6 gap-2" : "px-6 py-10 gap-3",
        className,
      )}
    >
      {Icon ? (
        <span
          className={cn(
            "inline-flex items-center justify-center rounded-full bg-muted text-muted-foreground",
            isCompact ? "size-9" : "size-11",
          )}
        >
          <Icon className={isCompact ? "size-4" : "size-5"} aria-hidden="true" />
        </span>
      ) : null}

      <div className="space-y-1 max-w-sm">
        <p className="text-sm font-medium text-foreground">{title}</p>
        {description ? (
          <p className="text-xs text-muted-foreground">{description}</p>
        ) : null}
      </div>

      {action ? <div className="pt-1">{action}</div> : null}
    </div>
  );
}
