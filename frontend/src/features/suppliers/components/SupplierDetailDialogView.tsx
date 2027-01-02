import {
  AlertCircle,
  FileText,
  Globe,
  Mail,
  MapPin,
  MessageCircle,
  Phone,
  StickyNote,
} from "lucide-react";
import { memo } from "react";
import { Link } from "react-router-dom";

import type { SupplierOut } from "@/api/generated/v1/models/supplierOut";
import { formatDateBR } from "@/lib/formatters";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Separator } from "@/components/ui/separator";

export interface SupplierDetailDialogViewProps {
  supplier?: SupplierOut;
  isLoading: boolean;
  error: unknown;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export const SupplierDetailDialogView = memo(function SupplierDetailDialogView({
  supplier,
  isLoading,
  error,
  open,
  onOpenChange,
}: SupplierDetailDialogViewProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[480px]">
        {isLoading ? (
          <>
            <DialogTitle className="sr-only">Carregando fornecedor...</DialogTitle>
            <DialogDescription className="sr-only">
              Carregando fornecedor...
            </DialogDescription>
            <div className="space-y-3 py-4">
              <Skeleton className="h-6 w-48" />
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-4 w-40" />
              <Skeleton className="h-4 w-32" />
            </div>
          </>
        ) : error ? (
          <>
            <DialogTitle className="sr-only">Erro ao carregar fornecedor</DialogTitle>
            <DialogDescription className="sr-only">
              Erro ao carregar fornecedor
            </DialogDescription>
            <Alert variant="destructive">
              <AlertCircle className="h-4 w-4" />
              <AlertDescription>
                Não foi possível carregar os dados do fornecedor.
              </AlertDescription>
            </Alert>
          </>
        ) : !supplier ? (
          <>
            <DialogTitle className="sr-only">Fornecedor não encontrado</DialogTitle>
            <DialogDescription className="sr-only">
              Fornecedor não encontrado
            </DialogDescription>
            <Alert>
              <AlertCircle className="h-4 w-4" />
              <AlertDescription>
                Fornecedor não encontrado.
              </AlertDescription>
            </Alert>
          </>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>{supplier.name}</DialogTitle>
              <DialogDescription className="sr-only">
                Detalhes do fornecedor
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={supplier.is_active ? "secondary" : "outline"}>
                  {supplier.is_active ? "Ativo" : "Inativo"}
                </Badge>
                {(supplier.contracts_count ?? 0) > 0 ? (
                  <Link
                    to={`/contracts?supplier_id=${supplier.uuid}`}
                    onClick={() => onOpenChange(false)}
                    className="inline-flex items-center gap-1 rounded-full border border-border px-2.5 py-0.5 text-xs text-foreground transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <FileText className="size-3" aria-hidden="true" />
                    {supplier.contracts_count}{" "}
                    {supplier.contracts_count === 1
                      ? "contrato vinculado"
                      : "contratos vinculados"}
                  </Link>
                ) : (
                  <Badge variant="outline" className="gap-1 font-normal">
                    <FileText className="size-3" aria-hidden="true" />
                    0 contratos vinculados
                  </Badge>
                )}
              </div>

              <Separator />

              <div className="grid grid-cols-1 gap-2">
                {supplier.email && (
                  <div className="flex items-center gap-2">
                    <Mail className="size-4 text-muted-foreground shrink-0" />
                    <a
                      href={`mailto:${supplier.email}`}
                      className="text-primary hover:underline truncate"
                    >
                      {supplier.email}
                    </a>
                  </div>
                )}

                {supplier.phone && (
                  <div className="flex items-center gap-2">
                    <Phone className="size-4 text-muted-foreground shrink-0" />
                    <span className="text-foreground">{supplier.phone}</span>
                    <a
                      href={`https://wa.me/55${supplier.phone.replace(/\D/g, "")}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-success-subtle-foreground hover:text-success"
                      title="Abrir WhatsApp"
                    >
                      <MessageCircle className="size-4" aria-hidden="true" />
                    </a>
                  </div>
                )}

                {supplier.website && (
                  <div className="flex items-center gap-2">
                    <Globe className="size-4 text-muted-foreground shrink-0" />
                    <a
                      href={supplier.website}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary hover:underline truncate"
                    >
                      {supplier.website}
                    </a>
                  </div>
                )}

                {(supplier.address || supplier.city || supplier.state) && (
                  <div className="flex items-start gap-2">
                    <MapPin className="size-4 text-muted-foreground shrink-0 mt-0.5" />
                    <span className="text-foreground">
                      {[
                        supplier.address,
                        [supplier.city, supplier.state].filter(Boolean).join(" - "),
                      ]
                        .filter(Boolean)
                        .join(", ")}
                    </span>
                  </div>
                )}

                {supplier.cnpj && (
                  <p className="text-muted-foreground">
                    CNPJ: {supplier.cnpj}
                  </p>
                )}

                {supplier.notes && (
                  <div className="flex items-start gap-2 pt-1">
                    <StickyNote className="size-4 text-muted-foreground shrink-0 mt-0.5" />
                    <p className="text-muted-foreground whitespace-pre-wrap">
                      {supplier.notes}
                    </p>
                  </div>
                )}
              </div>

              <Separator />

              <div>
                <p className="text-xs text-muted-foreground">
                  Cadastrado em: {formatDateBR(supplier.created_at)}
                </p>
                {supplier.updated_at !== supplier.created_at && (
                  <p className="text-xs text-muted-foreground">
                    Atualizado em: {formatDateBR(supplier.updated_at)}
                  </p>
                )}
              </div>
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
});
