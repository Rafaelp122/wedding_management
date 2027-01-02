import { memo } from "react";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { z } from "zod";

import { LogisticsItemsUpdateBody } from "@/api/generated/v1/zod/logistics/logistics";
import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
import type { SupplierOut } from "@/api/generated/v1/models/supplierOut";
import { formatCurrencyBR } from "@/lib/formatters";

import { FormDialog } from "@/components/form-dialog";
import { FormInput, FormSelect, FormSelectNullable, FormNumber, FormTextarea } from "@/components/form-fields";
import { ACQUISITION_STATUS_OPTIONS } from "@/features/logistics/constants";

export type EditItemFormData = z.input<typeof LogisticsItemsUpdateBody>;

export interface EditItemDialogViewProps {
  item: ItemOut;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (data: EditItemFormData) => void;
  isPending: boolean;
  contracts: ContractOut[];
  expenses?: ExpenseOut[];
  suppliers?: SupplierOut[];
}

export const EditItemDialogView = memo(function EditItemDialogView({
  item,
  open,
  onOpenChange,
  onSubmit,
  isPending,
  contracts,
  expenses = [],
  suppliers = [],
}: EditItemDialogViewProps) {
  const form = useForm<EditItemFormData>({
    resolver: zodResolver(LogisticsItemsUpdateBody),
    defaultValues: {
      name: item.name,
      description: item.description || "",
      quantity: item.quantity,
      estimated_unit_price:
        item.estimated_unit_price !== null &&
        item.estimated_unit_price !== undefined
          ? Number(item.estimated_unit_price)
          : null,
      contract: item.contract ?? null,
      expense: item.expense ?? null,
      supplier: item.contract ? null : (item.supplier ?? null),
      acquisition_status: item.acquisition_status,
    },
  });

  const selectedContract = useWatch({ control: form.control, name: "contract" });
  const selectedExpense = useWatch({ control: form.control, name: "expense" });
  const quantity =
    useWatch({ control: form.control, name: "quantity" }) ?? item.quantity;
  const estimatedUnitPrice = useWatch({
    control: form.control,
    name: "estimated_unit_price",
  });
  const numericUnitPrice =
    estimatedUnitPrice !== null &&
    estimatedUnitPrice !== undefined &&
    estimatedUnitPrice !== ""
      ? Number(estimatedUnitPrice)
      : NaN;
  const estimatedSubtotal = Number.isFinite(numericUnitPrice)
    ? numericUnitPrice * Number(quantity)
    : null;

  return (
    <FormDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Editar Item"
      description="Altere as informações do item logístico."
      form={form}
      onSubmit={form.handleSubmit(onSubmit)}
      isPending={isPending}
      submitLabel="Salvar"
      maxWidth="520px"
    >
      <FormInput
        control={form.control}
        name="name"
        label="Nome"
      />

      <FormTextarea
        control={form.control}
        name="description"
        label="Descrição"
      />

      <div className="grid grid-cols-2 gap-4">
        <FormNumber
          control={form.control}
          name="quantity"
          label="Quantidade"
          step="1"
          min={1}
          transformEmptyTo={1}
        />

        <FormNumber
          control={form.control}
          name="estimated_unit_price"
          label="Preço Unit. Est. (Opcional)"
          step="0.01"
          min={0}
          transformEmptyTo={null}
        />
      </div>

      {estimatedSubtotal !== null ? (
        <p className="text-xs text-muted-foreground -mt-2">
          Subtotal estimado:{" "}
          <span className="font-medium text-foreground">
            R$ {formatCurrencyBR(estimatedSubtotal)}
          </span>{" "}
          (apenas referência de cotação — não altera o orçamento realizado).
        </p>
      ) : null}

      <FormSelect
        control={form.control}
        name="acquisition_status"
        label="Status"
        items={ACQUISITION_STATUS_OPTIONS}
        getItemKey={(opt) => opt.value}
        getItemLabel={(opt) => opt.label}
        placeholder="Status"
      />

      {!selectedExpense ? (
        <FormSelectNullable
          control={form.control}
          name="contract"
          label="Contrato (Opcional)"
          items={contracts}
          getItemKey={(c) => c.uuid}
          getItemLabel={(c) =>
            c.name || c.supplier_name || c.description || c.uuid.substring(0, 8)
          }
          placeholder="Nenhum contrato"
        />
      ) : (
        <p className="text-xs text-muted-foreground">
          Vínculo atual: despesa avulsa (remova a despesa para associar a um contrato).
        </p>
      )}

      {!selectedContract ? (
        <>
          <FormSelectNullable
            control={form.control}
            name="expense"
            label="Despesa Avulsa (Opcional)"
            items={expenses}
            getItemKey={(e) => e.uuid}
            getItemLabel={(e) =>
              e.name || e.description || e.uuid.substring(0, 8)
            }
            placeholder="Nenhuma despesa"
          />
          <FormSelectNullable
            control={form.control}
            name="supplier"
            label="Fornecedor (Opcional)"
            items={suppliers}
            getItemKey={(s) => s.uuid}
            getItemLabel={(s) => s.name}
            placeholder="Nenhum fornecedor"
          />
        </>
      ) : (
        <p className="text-xs text-muted-foreground">
          Fornecedor e financeiro definidos pelo contrato selecionado.
        </p>
      )}
    </FormDialog>
  );
});
