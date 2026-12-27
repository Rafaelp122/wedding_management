import { memo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import {
  useContractsAddendumsCreate,
  useContractsUploadUrl,
  getContractsListQueryKey,
  getContractsSummaryGetQueryKey,
  getContractsDetailsReadQueryKey,
  getContractsReadQueryKey,
  getContractsAddendumsListQueryKey,
} from "@/api/generated/v1/endpoints/contracts/contracts";
import { getApiErrorInfo } from "@/api/error-utils";
import { uploadFileToR2 } from "@/services/r2";
import {
  CreateAddendumDialogView,
  type CreateAddendumFormData,
} from "./CreateAddendumDialogView";

export type { CreateAddendumFormData };

export interface CreateAddendumDialogProps {
  contractUuid: string;
  weddingUuid?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess?: () => void;
}

export const CreateAddendumDialog = memo(function CreateAddendumDialog({
  contractUuid,
  weddingUuid,
  open,
  onOpenChange,
  onSuccess,
}: CreateAddendumDialogProps) {
  const queryClient = useQueryClient();
  const [isUploading, setIsUploading] = useState(false);
  const { mutateAsync: createAddendum, isPending } = useContractsAddendumsCreate();
  const { mutateAsync: getUploadUrl } = useContractsUploadUrl();

  const handleSubmit = async (data: CreateAddendumFormData, file?: File | null) => {
    try {
      let pdfFileKey: string | undefined;
      if (file && weddingUuid) {
        setIsUploading(true);
        const uploadUrlRes = await getUploadUrl({
          data: {
            filename: file.name,
            wedding_id: weddingUuid,
          },
        });
        await uploadFileToR2(uploadUrlRes.data.upload_url, file);
        pdfFileKey = uploadUrlRes.data.object_key;
      }

      await createAddendum({
        contractId: contractUuid,
        data: {
          amount: data.amount,
          justification: data.justification,
          ...(pdfFileKey ? { pdf_file_key: pdfFileKey } : {}),
        },
      });

      toast.success("Termo aditivo criado com sucesso!");
      queryClient.invalidateQueries({
        queryKey: getContractsListQueryKey(),
      });
      queryClient.invalidateQueries({
        queryKey: getContractsSummaryGetQueryKey(),
      });
      queryClient.invalidateQueries({
        queryKey: getContractsDetailsReadQueryKey(contractUuid),
      });
      queryClient.invalidateQueries({
        queryKey: getContractsReadQueryKey(contractUuid),
      });
      queryClient.invalidateQueries({
        queryKey: getContractsAddendumsListQueryKey(contractUuid),
      });
      onOpenChange(false);
      onSuccess?.();
    } catch (error) {
      const { message } = getApiErrorInfo(
        error,
        "Erro ao criar termo aditivo.",
      );
      toast.error(message);
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <CreateAddendumDialogView
      open={open}
      onOpenChange={onOpenChange}
      onSubmit={handleSubmit}
      isPending={isPending || isUploading}
      allowFileUpload={Boolean(weddingUuid)}
    />
  );
});
