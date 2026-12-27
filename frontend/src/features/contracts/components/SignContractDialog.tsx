import { memo, useState } from "react";
import { toast } from "sonner";
import { useQueryClient } from "@tanstack/react-query";

import {
  getContractsSummaryGetQueryKey,
  useContractsSign,
  useContractsUploadUrl,
} from "@/api/generated/v1/endpoints/contracts/contracts";
import { getApiErrorInfo } from "@/api/error-utils";
import { uploadFileToR2 } from "@/services/r2";
import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import { SignContractDialogView } from "./SignContractDialogView";

interface SignContractDialogProps {
  contract: ContractOut | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}

export const SignContractDialog = memo(function SignContractDialog({
  contract,
  open,
  onOpenChange,
  onSuccess,
}: SignContractDialogProps) {
  const queryClient = useQueryClient();
  const [isUploading, setIsUploading] = useState(false);
  const { mutateAsync: signContract, isPending } = useContractsSign();
  const { mutateAsync: getUploadUrl } = useContractsUploadUrl();

  const handleConfirm = async (signedDate: string, file?: File | null) => {
    if (!contract) return;
    try {
      let pdfFileKey: string | undefined;
      if (file) {
        setIsUploading(true);
        const uploadUrlRes = await getUploadUrl({
          data: {
            filename: file.name,
            wedding_id: contract.wedding,
          },
        });
        await uploadFileToR2(uploadUrlRes.data.upload_url, file);
        pdfFileKey = uploadUrlRes.data.object_key;
      }

      await signContract({
        uuid: contract.uuid,
        data: {
          signed_date: signedDate,
          ...(pdfFileKey ? { pdf_file_key: pdfFileKey } : {}),
        },
      });

      queryClient.invalidateQueries({
        queryKey: getContractsSummaryGetQueryKey(),
      });
      toast.success("Contrato assinado formalmente com sucesso!");
      onOpenChange(false);
      onSuccess();
    } catch (error) {
      const { message } = getApiErrorInfo(
        error,
        "Erro ao formalizar assinatura do contrato.",
      );
      toast.error(message);
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <SignContractDialogView
      contract={contract}
      open={open}
      onOpenChange={onOpenChange}
      onConfirm={handleConfirm}
      isPending={isPending || isUploading}
    />
  );
});
