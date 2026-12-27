import { memo, useRef, useState } from "react";
import { Upload, Loader2, X, ExternalLink, Paperclip } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  CONTRACT_ALLOWED_FILE_ACCEPT,
  CONTRACT_ALLOWED_FILE_HINT,
} from "@/features/contracts/constants";

export interface ContractDocumentSectionViewProps {
  hasFile: boolean;
  fileName: string | null | undefined;
  onUpload: (file: File) => void;
  onRemove: () => void;
  onView?: () => void;
  isUploading: boolean;
  isRemoving: boolean;
  isDownloading?: boolean;
}

export const ContractDocumentSectionView = memo(function ContractDocumentSectionView({
  hasFile,
  fileName,
  onUpload,
  onRemove,
  onView,
  isUploading,
  isRemoving,
  isDownloading = false,
}: ContractDocumentSectionViewProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const handleUploadClick = () => {
    if (!selectedFile) return;
    onUpload(selectedFile);
    setSelectedFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const isBusy = isUploading || isRemoving || isDownloading;

  return (
    <div>
      <h4 className="text-sm font-semibold mb-2">Documento</h4>
      {hasFile ? (
        <div className="rounded-lg border bg-muted/30 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm min-w-0">
              <Paperclip className="size-4 text-muted-foreground shrink-0" aria-hidden="true" />
              <span className="font-medium truncate max-w-[260px]">
                {fileName || "documento"}
              </span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {onView ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-7 text-xs"
                  onClick={onView}
                  disabled={isBusy}
                >
                  {isDownloading ? (
                    <Loader2 className="size-3 mr-1 animate-spin" />
                  ) : (
                    <ExternalLink className="size-3 mr-1" />
                  )}
                  Abrir
                </Button>
              ) : null}
              <Button
                type="button"
                variant="destructive"
                size="sm"
                className="h-7 text-xs"
                onClick={onRemove}
                disabled={isBusy}
              >
                {isRemoving ? (
                  <Loader2 className="size-3 mr-1 animate-spin" />
                ) : (
                  <X className="size-3 mr-1" />
                )}
                Remover
              </Button>
            </div>
          </div>
        </div>
      ) : (
        <div className="rounded-lg border bg-muted/30 p-3">
          <div className="flex items-center gap-2">
            <Input
              ref={fileInputRef}
              type="file"
              accept={CONTRACT_ALLOWED_FILE_ACCEPT}
              className="flex-1 text-sm"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              disabled={isBusy}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 text-xs shrink-0"
              onClick={handleUploadClick}
              disabled={isBusy || !selectedFile}
            >
              {isUploading ? (
                <Loader2 className="size-3 mr-1 animate-spin" />
              ) : (
                <Upload className="size-3 mr-1" />
              )}
              Enviar
            </Button>
          </div>
          <p className="text-[11px] text-muted-foreground mt-1">
            {CONTRACT_ALLOWED_FILE_HINT}
          </p>
        </div>
      )}
    </div>
  );
});
