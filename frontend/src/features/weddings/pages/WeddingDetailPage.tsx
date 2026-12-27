import { useParams, Link } from "react-router-dom";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { useWeddingDetail } from "../hooks/useWeddingDetail";
import { useDashboardWedding } from "@/api/generated/v1/endpoints/dashboard/dashboard";
import { useWeddingsComplete, useWeddingsReopen } from "@/api/generated/v1/endpoints/weddings/weddings";
import { getApiErrorInfo } from "@/api/error-utils";
import { WeddingDetailTabs } from "@/features/weddings/components/WeddingDetailTabs";
import { EditWeddingDialog } from "@/features/weddings/components/EditWeddingDialog";
import { CancelWeddingDialog } from "@/features/weddings/components/CancelWeddingDialog";
import { PlannerContractDialog } from "@/features/weddings/components/PlannerContractDialog";
import { ConvertToPlanningDialog } from "@/features/weddings/components/ConvertToPlanningDialog";
import { WeddingHeader } from "@/features/weddings/components/WeddingHeader";
import { ExportReportDropdown } from "@/features/reporting/components/ExportReportDropdown";
import { calculateChecklistPercentage } from "@/features/weddings/utils/wedding-status";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { AlertCircle } from "lucide-react";

export default function WeddingDetailPage() {
  const { uuid } = useParams<{ uuid: string }>();
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [cancelDialogOpen, setCancelDialogOpen] = useState(false);
  const [plannerContractDialogOpen, setPlannerContractDialogOpen] = useState(false);
  const [convertToPlanningDialogOpen, setConvertToPlanningDialogOpen] = useState(false);

  const { data: response, isLoading, error, invalidateWeddingQueries } = useWeddingDetail(uuid!);
  const { mutate: completeWedding } = useWeddingsComplete();
  const { mutate: reopenWedding } = useWeddingsReopen();

  const wedding = response?.data;

  const overviewUuid = uuid!;
  const { data: overviewResponse, isLoading: isLoadingOverview } = useDashboardWedding(overviewUuid, {
    query: { enabled: !!overviewUuid },
  });
  const overview = overviewResponse?.data;
  const weddingDate = wedding?.date;

  const displayDate = useMemo(() => {
    if (!weddingDate) return "";
    const dateObj = new Date(weddingDate + "T00:00:00");
    const day = dateObj.getDate();
    const monthNames = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
    const month = monthNames[dateObj.getMonth()];
    const year = dateObj.getFullYear();
    return `${day} ${month} ${year}`;
  }, [weddingDate]);

  const checklistPercentage = useMemo(() => {
    if (!overview) return 0;
    return calculateChecklistPercentage(overview.tasks_completed, overview.tasks_total);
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
      <div className="flex flex-col gap-6 max-w-7xl mx-auto">
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>URL inválida</AlertTitle>
          <AlertDescription>
            Nenhum UUID de casamento foi encontrado na URL.
          </AlertDescription>
        </Alert>
        <div className="mt-4">
          <Button asChild variant="outline">
            <Link to="/weddings">
              Voltar para lista
            </Link>
          </Button>
        </div>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="flex flex-col gap-6 max-w-7xl mx-auto">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-100 w-full" />
      </div>
    );
  }
  if (error) {
    return (
      <div className="flex flex-col gap-6 max-w-7xl mx-auto">
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>Erro ao carregar casamento</AlertTitle>
          <AlertDescription>
            {error.message ||
              "Não foi possível carregar os dados do casamento."}
          </AlertDescription>
        </Alert>
        <div className="mt-4">
          <Button asChild variant="outline">
            <Link to="/weddings">
              Voltar para lista
            </Link>
          </Button>
        </div>
      </div>
    );
  }

  if (!wedding) {
    return (
      <div className="flex flex-col gap-6 max-w-7xl mx-auto">
        <Alert>
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>Casamento não encontrado</AlertTitle>
          <AlertDescription>
            O casamento solicitado não foi encontrado ou você não tem permissão
            para acessá-lo.
          </AlertDescription>
        </Alert>
        <div className="mt-4">
          <Button asChild variant="outline">
            <Link to="/weddings">
              Voltar para lista
            </Link>
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 max-w-7xl mx-auto animate-in fade-in duration-500">
      <WeddingHeader
        wedding={wedding}
        displayDate={displayDate}
        checklistPercentage={checklistPercentage}
        isLoadingOverview={isLoadingOverview}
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
          />
        }
      />

      {/* Tabs de conteúdo */}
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
    </div>
  );
}
