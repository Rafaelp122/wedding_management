import { useParams, Link } from "react-router-dom";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { AlertCircle } from "lucide-react";

import { useWeddingDetail } from "../hooks/useWeddingDetail";
import { useDashboardWedding } from "@/api/generated/v1/endpoints/dashboard/dashboard";
import {
  useWeddingsComplete,
  useWeddingsReopen,
} from "@/api/generated/v1/endpoints/weddings/weddings";
import { getApiErrorInfo } from "@/api/error-utils";
import { WeddingDetailTabs } from "@/features/weddings/components/WeddingDetailTabs";
import { EditWeddingDialog } from "@/features/weddings/components/EditWeddingDialog";
import { CancelWeddingDialog } from "@/features/weddings/components/CancelWeddingDialog";
import { PlannerContractDialog } from "@/features/weddings/components/PlannerContractDialog";
import { ConvertToPlanningDialog } from "@/features/weddings/components/ConvertToPlanningDialog";
import { WeddingHeader } from "@/features/weddings/components/WeddingHeader";
import { ExportReportDropdown } from "@/features/reporting/components/ExportReportDropdown";
import { calculateChecklistPercentage } from "@/features/weddings/utils/wedding-status";
import { formatDateBR } from "@/lib/formatters";
import { PageContainer } from "@/components/layouts/PageContainer";
import { ListPageErrorState } from "@/components/page-states";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

export default function WeddingDetailPage() {
  const { uuid } = useParams<{ uuid: string }>();
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [cancelDialogOpen, setCancelDialogOpen] = useState(false);
  const [plannerContractDialogOpen, setPlannerContractDialogOpen] = useState(false);
  const [convertToPlanningDialogOpen, setConvertToPlanningDialogOpen] = useState(false);

  const {
    data: response,
    isLoading,
    error,
    refetch,
    invalidateWeddingQueries,
  } = useWeddingDetail(uuid!);
  const { mutate: completeWedding } = useWeddingsComplete();
  const { mutate: reopenWedding, isPending: isReopening } = useWeddingsReopen();

  const wedding = response?.data;

  const overviewUuid = uuid!;
  const { data: overviewResponse, isLoading: isLoadingOverview } =
    useDashboardWedding(overviewUuid, {
      query: { enabled: !!overviewUuid },
    });
  const overview = overviewResponse?.data;
  const weddingDate = wedding?.date;

  const displayDate = useMemo(() => {
    if (!weddingDate) return "";
    return formatDateBR(weddingDate, {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  }, [weddingDate]);

  const checklistPercentage = useMemo(() => {
    if (!overview) return 0;
    return calculateChecklistPercentage(
      overview.tasks_completed,
      overview.tasks_total,
    );
  }, [overview]);

  const handleComplete = () => {
    if (!wedding) return;
    completeWedding(
      { uuid: wedding.uuid },
      {
        onSuccess: () => {
          toast.success("Casamento concluído com sucesso!");
          invalidateWeddingQueries();
        },
        onError: (err) => {
          const { message } = getApiErrorInfo(err, "Erro ao concluir casamento.");
          toast.error(message);
        },
      },
    );
  };

  const handleReopen = () => {
    if (!wedding) return;
    reopenWedding(
      { uuid: wedding.uuid },
      {
        onSuccess: () => {
          toast.success("Casamento reaberto com sucesso!");
          invalidateWeddingQueries();
        },
        onError: (err) => {
          const { message } = getApiErrorInfo(err, "Erro ao reabrir casamento.");
          toast.error(message);
        },
      },
    );
  };

  if (!uuid) {
    return (
      <PageContainer>
        <Alert variant="destructive">
          <AlertCircle className="size-4" aria-hidden="true" />
          <AlertTitle>URL inválida</AlertTitle>
          <AlertDescription>
            Nenhum UUID de casamento foi encontrado na URL.
          </AlertDescription>
        </Alert>
        <div>
          <Button asChild variant="outline">
            <Link to="/weddings">Voltar para lista</Link>
          </Button>
        </div>
      </PageContainer>
    );
  }

  if (isLoading) {
    return (
      <PageContainer>
        <Skeleton className="h-24 w-full rounded-xl" />
        <Skeleton className="h-10 w-full rounded-lg" />
        <Skeleton className="h-96 w-full rounded-xl" />
      </PageContainer>
    );
  }

  if (error) {
    const { message } = getApiErrorInfo(
      error,
      "Não foi possível carregar os dados do casamento.",
    );
    return (
      <PageContainer>
        <ListPageErrorState message={message} onRetry={refetch} />
        <div>
          <Button asChild variant="outline">
            <Link to="/weddings">Voltar para lista</Link>
          </Button>
        </div>
      </PageContainer>
    );
  }

  if (!wedding) {
    return (
      <PageContainer>
        <Alert>
          <AlertCircle className="size-4" aria-hidden="true" />
          <AlertTitle>Casamento não encontrado</AlertTitle>
          <AlertDescription>
            O casamento solicitado não foi encontrado ou você não tem permissão
            para acessá-lo.
          </AlertDescription>
        </Alert>
        <div>
          <Button asChild variant="outline">
            <Link to="/weddings">Voltar para lista</Link>
          </Button>
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer>
      <WeddingHeader
        wedding={wedding}
        displayDate={displayDate}
        checklistPercentage={checklistPercentage}
        isLoadingOverview={isLoadingOverview}
        isReopening={isReopening}
        onEditClick={() => setEditDialogOpen(true)}
        onCompleteClick={handleComplete}
        onCancelClick={() => setCancelDialogOpen(true)}
        onReopenClick={handleReopen}
        onPlannerContractClick={() => setPlannerContractDialogOpen(true)}
        onConvertToPlanningClick={() => setConvertToPlanningDialogOpen(true)}
        extraActions={
          <ExportReportDropdown
            weddingUuid={wedding.uuid}
            weddingName={`${wedding.groom_name}-${wedding.bride_name}`}
            className="h-9"
          />
        }
      />

      <WeddingDetailTabs
        wedding={wedding}
        overview={overview}
        onEditContract={() => setPlannerContractDialogOpen(true)}
      />

      <EditWeddingDialog
        wedding={wedding}
        open={editDialogOpen}
        onOpenChange={setEditDialogOpen}
        onSuccess={() => {
          invalidateWeddingQueries();
          setEditDialogOpen(false);
        }}
      />

      <CancelWeddingDialog
        wedding={wedding}
        open={cancelDialogOpen}
        onOpenChange={setCancelDialogOpen}
        onSuccess={() => {
          invalidateWeddingQueries();
          setCancelDialogOpen(false);
        }}
      />

      <PlannerContractDialog
        weddingUuid={wedding.uuid}
        contract={wedding.planner_contract}
        open={plannerContractDialogOpen}
        onOpenChange={setPlannerContractDialogOpen}
        onSuccess={invalidateWeddingQueries}
      />

      <ConvertToPlanningDialog
        wedding={wedding}
        open={convertToPlanningDialogOpen}
        onOpenChange={setConvertToPlanningDialogOpen}
        onSuccess={invalidateWeddingQueries}
        onOpenContractDialog={() => setPlannerContractDialogOpen(true)}
      />
    </PageContainer>
  );
}
