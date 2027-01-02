import { memo } from "react";
import { useForm, useWatch, type Resolver } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { z } from "zod";

import { LogisticsItemsCreateBody } from "@/api/generated/v1/zod/logistics/logistics";
import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import type { ExpenseOut } from "@/api/generated/v1/models/expenseOut";
import type { SupplierOut } from "@/api/generated/v1/models/supplierOut";
import { formatCurrencyBR } from "@/lib/formatters";

import { FormDialog } from "@/components/form-dialog";
import { FormInput, FormSelect, FormSelectNullable, FormNumber, FormTextarea } from "@/components/form-fields";
import {
  ACQUISITION_STATUS_OPTIONS,
  INITIAL_SCOPE_OPTIONS,
  PROCUREMENT_STATUS_OPTIONS,
} from "@/features/logistics/constants";

export type CreateItemFormData = z.input<typeof LogisticsItemsCreateBody>;

export interface CreateItemDialogViewProps {
  weddingUuid: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (data: CreateItemFormData, onDone: () => void) => void;
  isPending: boolean;
  contracts: ContractOut[];
  expenses?: ExpenseOut[];
  suppliers?: SupplierOut[];
}

export const CreateItemDialogView = memo(function CreateItemDialogView({
  weddingUuid,
  open,
  onOpenChange,
  onSubmit,
  isPending,
  contracts,
  expenses = [],
  suppliers = [],
}: CreateItemDialogViewProps) {
  const form = useForm<CreateItemFormData>({
    resolver: zodResolver(LogisticsItemsCreateBody) as Resolver<CreateItemFormData>,
    defaultValues: {
      wedding: weddingUuid,
      contract: null,
      expense: null,
      supplier: null,
      name: "",
      description: "",
      quantity: 1,
      estimated_unit_price: null,
      scope_status: "INCLUDED",
      procurement_status: "A_COTAR",
      acquisition_status: "PENDING",
    },
  });

  const selectedContract = useWatch({ control: form.control, name: "contract" });
  const selectedExpense = useWatch({ control: form.control, name: "expense" });
  const quantity = useWatch({ control: form.control, name: "quantity" }) ?? 1;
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
      title="Novo Item"
      description="Registre um item logístico vinculado ao evento."
      form={form}
      onSubmit={form.handleSubmit((data) => onSubmit(data, () => form.reset()))}
      isPending={isPending}
      submitLabel="Criar Item"
      maxWidth="520px"
    >
      <FormInput
        control={form.control}
        name="name"
        label="Nome"
        placeholder="Ex: Buquê de rosas"
      />

      <FormTextarea
        control={form.control}
        name="description"
        label="Descrição (Opcional)"
        placeholder="Detalhes do item..."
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

      <div className="grid grid-cols-3 gap-3">
        <FormSelect
          control={form.control}
          name="scope_status"
          label="Escopo Inicial"
          items={INITIAL_SCOPE_OPTIONS}
          getItemKey={(opt) => opt.value}
          getItemLabel={(opt) => opt.label}
          placeholder="Escopo"
        />

        <FormSelect
          control={form.control}
          name="procurement_status"
          label="Cotação"
          items={PROCUREMENT_STATUS_OPTIONS}
          getItemKey={(opt) => opt.value}
          getItemLabel={(opt) => opt.label}
          placeholder="Cotação"
        />

        <FormSelect
          control={form.control}
          name="acquisition_status"
          label="Status"
          items={ACQUISITION_STATUS_OPTIONS}
          getItemKey={(opt) => opt.value}
          getItemLabel={(opt) => opt.label}
          placeholder="Status"
        />
      </div>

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
