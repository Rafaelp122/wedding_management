import { memo } from "react";
import { AlertTriangle, Loader2 } from "lucide-react";

import {
  CONTRACT_ALLOWED_FILE_ACCEPT,
  CONTRACT_ALLOWED_FILE_HINT,
  CONTRACT_STATUS_OPTIONS,
} from "@/features/contracts/constants";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Form } from "@/components/ui/form";
import { Button } from "@/components/ui/button";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";

import { FormInput, FormSelect, FormNumber, FormTextarea } from "@/components/form-fields";
import { ContractExistingItemsPicker } from "./ContractExistingItemsPicker";
import { ContractItemDrafts } from "./ContractItemDrafts";
import { ContractCreateExpenseFields } from "./ContractCreateExpenseFields";
import { useContractUploadForm } from "../hooks/useContractUploadForm";

interface ContractUploadDialogProps {
  weddingUuid: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

export const ContractUploadDialog = memo(function ContractUploadDialog({
  weddingUuid,
  open,
  onOpenChange,
  onSuccess,
}: ContractUploadDialogProps) {
  const {
    form,
    suppliers,
    categories,
    unlinkedItems,
    selectedExistingItemUuids,
    setSelectedExistingItemUuids,
    setSelectedFile,
    itemDrafts,
    setItemDrafts,
    handleExpenseChange,
    isSubmitting,
    onSubmit,
    handleOpenChange,
  } = useContractUploadForm({
    weddingUuid,
    open,
    onOpenChange,
    onSuccess,
  });

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-[640px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Novo Contrato</DialogTitle>
          <DialogDescription>
            Vincule um fornecedor a este evento com um novo contrato.
          </DialogDescription>
        </DialogHeader>

        <Alert variant="default" className="border-amber-200 bg-amber-50 dark:border-amber-900 dark:bg-amber-950/40">
          <AlertTriangle className="size-4 text-amber-600 dark:text-amber-400" />
          <AlertDescription className="text-amber-800 dark:text-amber-200 text-xs">
            Este sistema não substitui consultoria jurídica. Documentos são
            armazenados apenas para referência.
          </AlertDescription>
        </Alert>

        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
            <FormSelect
              control={form.control}
              name="supplier"
              label="Fornecedor"
              items={suppliers}
              getItemKey={(s) => s.uuid}
              getItemLabel={(s) => s.name}
              placeholder="Selecione um fornecedor"
            />

            <FormInput
              control={form.control}
              name="name"
              label="Nome do Contrato"
              placeholder="Ex: Buffet Completo"
            />

            <FormTextarea
              control={form.control}
              name="description"
              label="Descrição"
              placeholder="Descreva o objeto do contrato..."
            />

            <div className="grid grid-cols-2 gap-4">
              <FormNumber
                control={form.control}
                name="total_amount"
                label="Valor Total"
              />

              <FormSelect
                control={form.control}
                name="status"
                label="Status"
                items={CONTRACT_STATUS_OPTIONS.filter(
                  (o) => o.value !== "CANCELED" && o.value !== "SIGNED",
                )}
                getItemKey={(o) => o.value}
                getItemLabel={(o) => o.label}
              />
            </div>

            <Separator />

            <div className="space-y-1">
              <label className="text-sm font-medium">Documento (Opcional)</label>
              <Input
                type="file"
                accept={CONTRACT_ALLOWED_FILE_ACCEPT}
                className="text-sm"
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              />
              <p className="text-[11px] text-muted-foreground">
                {CONTRACT_ALLOWED_FILE_HINT}
              </p>
            </div>

            <Separator />

            <ContractExistingItemsPicker
              items={unlinkedItems}
              selectedUuids={selectedExistingItemUuids}
              onChange={setSelectedExistingItemUuids}
            />

            <ContractItemDrafts
              drafts={itemDrafts}
              onDraftsChange={setItemDrafts}
            />

            <Separator />

            <ContractCreateExpenseFields
              categories={categories}
              onExpenseChange={handleExpenseChange}
            />

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => handleOpenChange(false)}
                disabled={isSubmitting}
              >
                Cancelar
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting && <Loader2 className="mr-2 size-4 animate-spin" />}
                Criar Contrato
              </Button>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  );
});
