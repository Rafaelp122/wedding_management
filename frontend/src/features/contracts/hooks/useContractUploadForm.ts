import { useState, useCallback, useEffect } from "react";
import { useForm, type Resolver } from "react-hook-form";
import { useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { toast } from "sonner";
import type { z } from "zod";

import {
  getContractsListQueryKey,
  getContractsSummaryGetQueryKey,
  useContractsCreateFull,
  useContractsUploadUrl,
} from "@/api/generated/v1/endpoints/contracts/contracts";
import {
  useLogisticsItemsList,
  getLogisticsItemsListQueryKey,
  getLogisticsItemsSummaryGetQueryKey,
} from "@/api/generated/v1/endpoints/logistics/logistics";
import { invalidateWeddingFinanceQueries } from "@/features/finances/utils/invalidateFinanceQueries";
import { useSuppliersList } from "@/api/generated/v1/endpoints/suppliers/suppliers";
import { useFinancesCategoriesList } from "@/api/generated/v1/endpoints/finances/finances";
import { ContractsCreateBody } from "@/api/generated/v1/zod/contracts/contracts";
import { uploadFileToR2 } from "@/services/r2";
import { getApiErrorInfo } from "@/api/error-utils";
import type { ItemDraft } from "../components/ContractItemDrafts";
import type { ItemIn } from "@/api/generated/v1/models/itemIn";

export type CreateContractFormData = z.input<typeof ContractsCreateBody>;

export interface ExpenseFieldsState {
  checked: boolean;
  category: string;
  numInstallments: number;
  firstDueDate: string;
}

export interface UseContractUploadFormProps {
  weddingUuid: string;
  open?: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

/**
 * Hook para gerenciar o estado e submissão do formulário de criação de contrato.
 * Encapsula a lógica de formulário, busca sob demanda (fornecedores e categorias),
 * upload de documentos para o R2, rascunhos de itens e despesa vinculada opcional.
 */
export function useContractUploadForm({
  weddingUuid,
  open = true,
  onOpenChange,
  onSuccess,
}: UseContractUploadFormProps) {
  const queryClient = useQueryClient();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [itemDrafts, setItemDrafts] = useState<ItemDraft[]>([]);
  const [selectedExistingItemUuids, setSelectedExistingItemUuids] = useState<
    string[]
  >([]);
  const [expenseChecked, setExpenseChecked] = useState(true);
  const [expenseCategory, setExpenseCategory] = useState("");
  const [expenseNumInstallments, setExpenseNumInstallments] = useState(1);
  const [expenseFirstDueDate, setExpenseFirstDueDate] = useState(
    () => new Date().toLocaleDateString("sv"),
  );

  const { mutateAsync: createFull } = useContractsCreateFull();
  const { mutateAsync: getUploadUrl } = useContractsUploadUrl();

  const { data: suppliersResponse } = useSuppliersList(undefined, {
    query: { enabled: open },
  });
  const suppliers = suppliersResponse?.data?.items ?? [];

  const { data: categoriesResponse } = useFinancesCategoriesList(
    { wedding_id: weddingUuid },
    { query: { enabled: open && Boolean(weddingUuid) } },
  );
  const categories = categoriesResponse?.data?.items ?? [];

  const { data: unlinkedItemsResponse } = useLogisticsItemsList(
    { wedding_id: weddingUuid, unlinked_only: true, limit: 100 },
    { query: { enabled: open && Boolean(weddingUuid) } },
  );
  const unlinkedItems = (unlinkedItemsResponse?.data?.items ?? []).filter(
    (item) => item.scope_status !== "DISCARDED",
  );

  const form = useForm<CreateContractFormData>({
    resolver: zodResolver(ContractsCreateBody) as Resolver<CreateContractFormData>,
    defaultValues: {
      wedding: weddingUuid,
      supplier: "",
      name: "",
      total_amount: undefined,
      status: "DRAFT",
      description: "",
    },
  });

  useEffect(() => {
    form.reset({
      wedding: weddingUuid,
      supplier: "",
      name: "",
      total_amount: undefined,
      status: "DRAFT",
      description: "",
    });
  }, [form, weddingUuid]);

  // Sugere o valor total do contrato com base na soma estimada dos itens
  // somente enquanto o usuário não tiver editado o campo manualmente.
  useEffect(() => {
    if (form.formState.dirtyFields.total_amount) return;

    const selectedSet = new Set(selectedExistingItemUuids);
    const existingSum = unlinkedItems.reduce((acc, item) => {
      if (!selectedSet.has(item.uuid)) return acc;
      const unit = item.estimated_unit_price
        ? Number(item.estimated_unit_price)
        : NaN;
      return Number.isFinite(unit) ? acc + unit * item.quantity : acc;
    }, 0);
    const draftsSum = itemDrafts.reduce((acc, draft) => {
      if (
        draft.estimated_unit_price === null ||
        draft.estimated_unit_price === undefined
      ) {
        return acc;
      }
      return acc + draft.estimated_unit_price * draft.quantity;
    }, 0);

    const suggested = Number((existingSum + draftsSum).toFixed(2));
    if (suggested > 0) {
      form.setValue("total_amount", suggested, { shouldDirty: false });
    }
  }, [form, itemDrafts, selectedExistingItemUuids, unlinkedItems]);

  const handleExpenseChange = useCallback((v: ExpenseFieldsState) => {
    setExpenseChecked(v.checked);
    setExpenseCategory(v.category);
    setExpenseNumInstallments(v.numInstallments);
    setExpenseFirstDueDate(v.firstDueDate);
  }, []);

  const handleOpenChange = useCallback(
    (nextOpen: boolean) => {
      if (!nextOpen) {
        form.reset();
        setItemDrafts([]);
        setSelectedExistingItemUuids([]);
        setSelectedFile(null);
        setExpenseChecked(true);
        setExpenseCategory("");
        setExpenseNumInstallments(1);
        setExpenseFirstDueDate(new Date().toLocaleDateString("sv"));
      }
      onOpenChange(nextOpen);
    },
    [form, onOpenChange],
  );

  const onSubmit = async (data: CreateContractFormData) => {
    if (expenseChecked && !expenseCategory) {
      toast.error(
        "Selecione a categoria da despesa ou desmarque a criação automática.",
      );
      return;
    }

    try {
      let pdfFileKey: string | null = null;
      if (selectedFile) {
        const uploadUrlRes = await getUploadUrl({
          data: {
            filename: selectedFile.name,
            wedding_id: weddingUuid,
          },
        });

        await uploadFileToR2(uploadUrlRes.data.upload_url, selectedFile);

        pdfFileKey = uploadUrlRes.data.object_key;
      }

      const items: ItemIn[] = itemDrafts.map((d) => ({
        wedding: data.wedding,
        name: d.name,
        quantity: d.quantity,
        estimated_unit_price: d.estimated_unit_price ?? null,
        acquisition_status: d.acquisition_status,
      }));

      await createFull({
        data: {
          wedding: data.wedding,
          supplier: data.supplier,
          name: data.name,
          total_amount: data.total_amount,
          status: data.status,
          description: data.description,
          items,
          existing_item_uuids: selectedExistingItemUuids,
          create_expense: expenseChecked,
          expense_category: expenseChecked ? expenseCategory : null,
          expense_num_installments: expenseChecked
            ? expenseNumInstallments
            : null,
          expense_first_due_date: expenseChecked ? expenseFirstDueDate : null,
          pdf_file_key: pdfFileKey,
        },
      });

      queryClient.invalidateQueries({
        queryKey: getContractsListQueryKey(),
      });
      queryClient.invalidateQueries({
        queryKey: getContractsSummaryGetQueryKey(),
      });
      if (items.length > 0 || selectedExistingItemUuids.length > 0) {
        queryClient.invalidateQueries({
          queryKey: getLogisticsItemsListQueryKey(),
        });
        queryClient.invalidateQueries({
          queryKey: getLogisticsItemsSummaryGetQueryKey(),
        });
      }
      if (expenseChecked) {
        invalidateWeddingFinanceQueries(queryClient, weddingUuid);
      }

      toast.success("Contrato criado com sucesso!");
      form.reset();
      setItemDrafts([]);
      setSelectedExistingItemUuids([]);
      setSelectedFile(null);
      onSuccess();
    } catch (error) {
      const { message } = getApiErrorInfo(error, "Erro ao criar contrato.");
      toast.error(message);
    }
  };

  return {
    form,
    suppliers,
    categories,
    unlinkedItems,
    selectedExistingItemUuids,
    setSelectedExistingItemUuids,
    selectedFile,
    setSelectedFile,
    itemDrafts,
    setItemDrafts,
    isSubmitting: form.formState.isSubmitting,
    handleExpenseChange,
    handleOpenChange,
    onSubmit,
  };
}
