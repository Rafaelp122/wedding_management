import { memo } from "react";

import {
  useLogisticsItemsCreate,
} from "@/api/generated/v1/endpoints/logistics/logistics";
import { useContractsList } from "@/api/generated/v1/endpoints/contracts/contracts";
import { useFinancesExpensesList } from "@/api/generated/v1/endpoints/finances/finances";
import { useSuppliersList } from "@/api/generated/v1/endpoints/suppliers/suppliers";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import {
  CreateItemDialogView,
  type CreateItemFormData,
} from "./CreateItemDialogView";

interface CreateItemDialogProps {
  weddingUuid: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

export const CreateItemDialog = memo(function CreateItemDialog({
  weddingUuid,
  open,
  onOpenChange,
  onSuccess,
}: CreateItemDialogProps) {
  const { mutate, isPending } = useLogisticsItemsCreate();

  const { data: contractsResponse } = useContractsList(
    { wedding_id: weddingUuid },
    { query: { enabled: open && Boolean(weddingUuid) } },
  );
  const contracts = contractsResponse?.data?.items ?? [];

  const { data: expensesResponse } = useFinancesExpensesList(
    { wedding_id: weddingUuid, limit: 100 },
    { query: { enabled: open && Boolean(weddingUuid) } },
  );
  const expenses = expensesResponse?.data?.items ?? [];

  const { data: suppliersResponse } = useSuppliersList(undefined, {
    query: { enabled: open },
  });
  const suppliers = suppliersResponse?.data?.items ?? [];

  const onSubmit = (data: CreateItemFormData, onDone: () => void) => {
    const sanitized: CreateItemFormData = data.contract
      ? { ...data, expense: null, supplier: null }
      : data.expense
        ? { ...data, contract: null }
        : data;

    mutate(
      { data: sanitized },
      createMutationCallbacks({
        successMsg: "Item criado com sucesso!",
        fallbackErrorMsg: "Erro ao criar item.",
        onSuccess: () => {
          onDone();
          onSuccess();
        },
      }),
    );
  };

  return (
    <CreateItemDialogView
      weddingUuid={weddingUuid}
      open={open}
      onOpenChange={onOpenChange}
      onSubmit={onSubmit}
      isPending={isPending}
      contracts={contracts}
      expenses={expenses}
      suppliers={suppliers}
    />
  );
});
