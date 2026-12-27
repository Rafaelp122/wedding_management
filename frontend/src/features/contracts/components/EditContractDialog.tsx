import { memo } from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  getContractsDetailsReadQueryKey,
  getContractsListQueryKey,
  getContractsReadQueryKey,
  getContractsSummaryGetQueryKey,
  useContractsUpdate,
} from "@/api/generated/v1/endpoints/contracts/contracts";
import { useSuppliersList } from "@/api/generated/v1/endpoints/suppliers/suppliers";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import type { ContractPatchIn } from "@/api/generated/v1/models/contractPatchIn";

import { buildPatchPayload } from "@/lib/patch-payload";
import {
  EditContractDialogView,
  type EditContractFormData,
} from "./EditContractDialogView";

interface EditContractDialogProps {
  contract: ContractOut;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

export const EditContractDialog = memo(function EditContractDialog({
  contract,
  open,
  onOpenChange,
  onSuccess,
}: EditContractDialogProps) {
  const queryClient = useQueryClient();
  const { mutate, isPending } = useContractsUpdate();
  const isPlanner = contract.contract_type === "PLANNER";
  const isSigned = contract.status === "SIGNED";

  const { data: suppliersResponse } = useSuppliersList(undefined, {
    query: { enabled: open && !isPlanner },
  });
  const suppliers = suppliersResponse?.data?.items ?? [];

  const onSubmit = (data: EditContractFormData) => {
    const normalizedExp = data.expiration_date ? data.expiration_date : null;
    const original: Record<string, unknown> = {
      supplier: contract.supplier ?? null,
      name: contract.name || "",
      total_amount: Number(contract.total_amount),
      description: contract.description || "",
      expiration_date: contract.expiration_date ?? null,
      alert_days_before: contract.alert_days_before ?? 30,
    };
    const modified: Record<string, unknown> = {
      supplier: isPlanner ? null : (data.supplier ?? null),
      name: data.name,
      total_amount: isSigned ? Number(contract.total_amount) : data.total_amount,
      description: data.description ?? "",
      expiration_date: normalizedExp,
      alert_days_before: data.alert_days_before ?? 30,
    };

    const allowedKeys = [
      ...(isPlanner ? [] : ["supplier"]),
      "name",
      ...(isSigned ? [] : ["total_amount"]),
      "description",
      "expiration_date",
      "alert_days_before",
    ];

    const payload = buildPatchPayload(original, modified, allowedKeys);

    if (Object.keys(payload).length === 0) {
      onOpenChange(false);
      return;
    }

    mutate(
      { uuid: contract.uuid, data: payload as ContractPatchIn },
      createMutationCallbacks({
        successMsg: "Contrato atualizado com sucesso!",
        fallbackErrorMsg: "Erro ao atualizar contrato.",
        onSuccess: () => {
          queryClient.invalidateQueries({
            queryKey: getContractsListQueryKey(),
          });
          queryClient.invalidateQueries({
            queryKey: getContractsSummaryGetQueryKey(),
          });
          queryClient.invalidateQueries({
            queryKey: getContractsReadQueryKey(contract.uuid),
          });
          queryClient.invalidateQueries({
            queryKey: getContractsDetailsReadQueryKey(contract.uuid),
          });
          onOpenChange(false);
          onSuccess();
        },
      }),
    );
  };

  return (
    <EditContractDialogView
      contract={contract}
      open={open}
      onOpenChange={onOpenChange}
      onSubmit={onSubmit}
      isPending={isPending}
      suppliers={suppliers}
    />
  );
});
