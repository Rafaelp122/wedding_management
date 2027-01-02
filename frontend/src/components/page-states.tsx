import { AlertCircle } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

interface ListPageLoadingStateProps {
  /** Exibe o skeleton de cabeçalho apenas quando a página inteira está carregando. */
  withHeader?: boolean;
}

export function ListPageLoadingState({
  withHeader = true,
}: ListPageLoadingStateProps) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Carregando dados"
      className="flex flex-col gap-6"
    >
      {withHeader ? (
        <div className="flex items-center justify-between">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-10 w-32" />
        </div>
      ) : null}
      <Skeleton className="h-80 w-full rounded-lg" />
    </div>
  );
}

interface ListPageErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function ListPageErrorState({
  message,
  onRetry,
}: ListPageErrorStateProps) {
  return (
    <Alert variant="destructive">
      <AlertCircle className="size-4" aria-hidden="true" />
      <AlertTitle>Erro ao carregar dados</AlertTitle>
      <AlertDescription className="space-y-3">
        <p>{message}</p>
        {onRetry ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRetry}
          >
            Tentar novamente
          </Button>
        ) : null}
      </AlertDescription>
    </Alert>
  );
}
