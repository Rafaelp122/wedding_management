import { memo } from "react";

import {
  useLogisticsItemsUpdate,
} from "@/api/generated/v1/endpoints/logistics/logistics";
import { useContractsList } from "@/api/generated/v1/endpoints/contracts/contracts";
import { useFinancesExpensesList } from "@/api/generated/v1/endpoints/finances/finances";
import { useSuppliersList } from "@/api/generated/v1/endpoints/suppliers/suppliers";
import { createMutationCallbacks } from "@/hooks/use-mutation-toast";
import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import type { ItemPatchIn } from "@/api/generated/v1/models/itemPatchIn";

import { buildPatchPayload } from "@/lib/patch-payload";
import {
  EditItemDialogView,
  type EditItemFormData,
} from "./EditItemDialogView";

function normalizePrice(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

interface EditItemDialogProps {
  item: ItemOut;
  weddingUuid: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

export const EditItemDialog = memo(function EditItemDialog({
  item,
  weddingUuid,
  open,
  onOpenChange,
  onSuccess,
}: EditItemDialogProps) {
  const { mutate, isPending } = useLogisticsItemsUpdate();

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

  const onSubmit = (data: EditItemFormData) => {
    const nextContract = data.contract ?? null;
    const nextExpense = nextContract ? null : (data.expense ?? null);
    const nextSupplier = nextContract ? null : (data.supplier ?? null);

    const original: Record<string, unknown> = {
      name: item.name,
      description: item.description || "",
      quantity: item.quantity,
      estimated_unit_price: normalizePrice(item.estimated_unit_price),
      contract: item.contract ?? null,
      expense: item.expense ?? null,
      supplier: item.contract ? null : (item.supplier ?? null),
      acquisition_status: item.acquisition_status,
    };
    const modified: Record<string, unknown> = {
      name: data.name,
      description: data.description,
      quantity: data.quantity,
      estimated_unit_price: normalizePrice(data.estimated_unit_price),
      contract: nextContract,
      expense: nextExpense,
      supplier: nextSupplier,
      acquisition_status: data.acquisition_status,
    };

    const payload = buildPatchPayload(original, modified, [
      "name",
      "description",
      "quantity",
      "estimated_unit_price",
      "contract",
      "expense",
      "supplier",
      "acquisition_status",
    ]);

    if (Object.keys(payload).length === 0) {
      onOpenChange(false);
      return;
    }

    mutate(
      { uuid: item.uuid, data: payload as ItemPatchIn },
      createMutationCallbacks({
        successMsg: "Item atualizado com sucesso!",
        fallbackErrorMsg: "Erro ao atualizar item.",
        onSuccess: () => onSuccess(),
      }),
    );
  };

  return (
    <EditItemDialogView
      item={item}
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
