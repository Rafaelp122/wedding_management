import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { PageCardContainer } from "./PageCardContainer";

export interface SectionCardProps {
  id?: string;
  icon?: LucideIcon;
  title: string;
  count?: number;
  description?: string;
  headerAction?: ReactNode;
  subHeader?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  className?: string;
  headerClassName?: string;
  contentClassName?: string;
}

/**
 * Painel de seção padronizado para composição dentro de abas de detalhe.
 * Reutiliza ``PageCardContainer`` mantendo bordas, sombras e tipografia do DESIGN.md.
 */
export function SectionCard({
  id,
  icon: Icon,
  title,
  count,
  description,
  headerAction,
  subHeader,
  footer,
  children,
  className,
  headerClassName,
  contentClassName,
}: SectionCardProps) {
  return (
    <PageCardContainer
      id={id}
      className={cn("scroll-mt-20 flex flex-col", className)}
    >
      <div
        className={cn(
          "p-4 sm:p-5 border-b border-border space-y-3 shrink-0",
          headerClassName,
        )}
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 space-y-1">
            <div className="flex items-center gap-2 min-w-0">
              {Icon ? (
                <Icon
                  className="size-4.5 text-primary shrink-0"
                  aria-hidden="true"
                />
              ) : null}
              <h3 className="text-base font-semibold tracking-tight text-foreground font-heading truncate">
                {title}
              </h3>
              {count !== undefined ? (
                <Badge
                  variant="secondary"
                  className="font-mono text-xs font-medium px-2 py-0.5 rounded-full shrink-0"
                >
                  {count}
                </Badge>
              ) : null}
            </div>
            {description ? (
              <p className="text-xs text-muted-foreground">{description}</p>
            ) : null}
          </div>

          {headerAction ? (
            <div className="shrink-0 w-full sm:w-auto">{headerAction}</div>
          ) : null}
        </div>

        {subHeader ? <div className="min-w-0">{subHeader}</div> : null}
      </div>

      <div className={cn("p-4 sm:p-5 flex-1 min-h-0", contentClassName)}>
        {children}
      </div>

      {footer ? <div className="mt-auto shrink-0">{footer}</div> : null}
    </PageCardContainer>
  );
}
