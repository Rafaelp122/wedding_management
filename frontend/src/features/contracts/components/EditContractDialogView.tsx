import { memo, useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import type { SupplierOut } from "@/api/generated/v1/models/supplierOut";

import { FormDialog } from "@/components/form-dialog";
import {
  FormInput,
  FormSelect,
  FormNumber,
  FormTextarea,
} from "@/components/form-fields";
import {
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";

const editContractSchema = z.object({
  supplier: z.string().nullable().optional(),
  name: z.string().trim().min(1, "Informe o nome do contrato").max(255),
  description: z.string().optional(),
  total_amount: z.number().min(0, "Valor inválido").optional(),
  expiration_date: z.string().nullable().optional(),
  alert_days_before: z.number().int().min(0).max(365).optional(),
});

export type EditContractFormData = z.infer<typeof editContractSchema>;

export interface EditContractDialogViewProps {
  contract: ContractOut;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (data: EditContractFormData) => void;
  isPending: boolean;
  suppliers: SupplierOut[];
}

export const EditContractDialogView = memo(function EditContractDialogView({
  contract,
  open,
  onOpenChange,
  onSubmit,
  isPending,
  suppliers,
}: EditContractDialogViewProps) {
  const isSigned = contract.status === "SIGNED";
  const isPlanner = contract.contract_type === "PLANNER";

  const form = useForm<EditContractFormData>({
    resolver: zodResolver(editContractSchema),
    defaultValues: {
      supplier: contract.supplier ?? null,
      name: contract.name || "",
      total_amount: Number(contract.total_amount),
      description: contract.description || "",
      expiration_date: contract.expiration_date ?? "",
      alert_days_before: contract.alert_days_before ?? 30,
    },
  });

  useEffect(() => {
    if (open) {
      form.reset({
        supplier: contract.supplier ?? null,
        name: contract.name || "",
        total_amount: Number(contract.total_amount),
        description: contract.description || "",
        expiration_date: contract.expiration_date ?? "",
        alert_days_before: contract.alert_days_before ?? 30,
      });
    }
  }, [open, contract, form]);

  return (
    <FormDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Editar Contrato"
      description={
        isSigned
          ? "Metadados editáveis. O valor de contratos assinados só pode ser alterado via termo aditivo."
          : "Altere os metadados do contrato."
      }
      form={form}
      onSubmit={form.handleSubmit(onSubmit)}
      isPending={isPending}
      submitLabel="Salvar"
      maxWidth="520px"
    >
      {!isPlanner ? (
        <FormSelect
          control={form.control}
          name="supplier"
          label="Fornecedor"
          items={suppliers}
          getItemKey={(s) => s.uuid}
          getItemLabel={(s) => s.name}
          placeholder="Selecione um fornecedor"
        />
      ) : null}

      <FormInput
        control={form.control}
        name="name"
        label="Nome do Contrato"
      />

      <FormTextarea
        control={form.control}
        name="description"
        label="Descrição"
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <FormNumber
          control={form.control}
          name="total_amount"
          label={isSigned ? "Valor Base (Bloqueado)" : "Valor Total"}
          disabled={isSigned}
        />

        <FormNumber
          control={form.control}
          name="alert_days_before"
          label="Alerta Prévio (dias)"
          step="1"
          min={0}
          transformEmptyTo={30}
        />
      </div>

      <FormField
        control={form.control}
        name="expiration_date"
        render={({ field }) => (
          <FormItem>
            <FormLabel>Validade / Vencimento (Opcional)</FormLabel>
            <FormControl>
              <Input
                type="date"
                value={field.value ?? ""}
                onChange={(e) => field.onChange(e.target.value)}
                onBlur={field.onBlur}
                name={field.name}
                ref={field.ref}
              />
            </FormControl>
            <FormMessage />
          </FormItem>
        )}
      />
    </FormDialog>
  );
});
