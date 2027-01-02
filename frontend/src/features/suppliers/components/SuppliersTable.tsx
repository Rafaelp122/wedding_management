import { memo } from "react";
import { Edit, Eye, Trash2 } from "lucide-react";

import type { SupplierOut } from "@/api/generated/v1/models/supplierOut";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenuItem,
  DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { TableRowActionsMenu } from "@/components/table-row-actions-menu";
import { formatDateBR } from "@/lib/formatters";

interface SuppliersTableProps {
  suppliers: SupplierOut[];
  onEdit: (supplier: SupplierOut) => void;
  onDelete: (supplier: SupplierOut) => void;
  onDetail?: (uuid: string) => void;
}

/**
 * Tabela de apresentação (Dumb) para listagem global de fornecedores (ADR-024).
 */
export const SuppliersTable = memo(function SuppliersTable({
  suppliers,
  onEdit,
  onDelete,
  onDetail,
}: SuppliersTableProps) {
  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40 hover:bg-muted/40">
            <TableHead>Fornecedor</TableHead>
            <TableHead>E-mail</TableHead>
            <TableHead>Telefone</TableHead>
            <TableHead>CNPJ</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Cadastrado em</TableHead>
            <TableHead className="w-20 text-right">Ações</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {suppliers.map((supplier) => (
            <TableRow
              key={supplier.uuid}
              className={onDetail ? "transition-colors hover:bg-muted/50" : undefined}
            >
              <TableCell className="font-medium truncate max-w-52 p-0">
                {onDetail ? (
                  <Button
                    type="button"
                    variant="link"
                    title={supplier.name}
                    className="h-auto w-full justify-start px-4 py-3 text-sm font-medium text-foreground hover:no-underline"
                    onClick={() => onDetail(supplier.uuid)}
                  >
                    <span className="truncate">{supplier.name}</span>
                  </Button>
                ) : (
                  <div
                    title={supplier.name}
                    className="px-4 py-3 text-sm font-medium text-foreground truncate"
                  >
                    {supplier.name}
                  </div>
                )}
              </TableCell>
              <TableCell className="text-muted-foreground">
                {supplier.email || "—"}
              </TableCell>
              <TableCell className="font-mono tabular-nums text-xs text-muted-foreground whitespace-nowrap">
                {supplier.phone || "—"}
              </TableCell>
              <TableCell className="font-mono tabular-nums text-xs text-muted-foreground whitespace-nowrap">
                {supplier.cnpj || "—"}
              </TableCell>
              <TableCell>
                <Badge variant={supplier.is_active ? "secondary" : "outline"}>
                  {supplier.is_active ? "Ativo" : "Inativo"}
                </Badge>
              </TableCell>
              <TableCell className="text-muted-foreground whitespace-nowrap">
                {formatDateBR(supplier.created_at)}
              </TableCell>
              <TableCell className="text-right">
                <TableRowActionsMenu>
                  {onDetail ? (
                    <DropdownMenuItem onClick={() => onDetail(supplier.uuid)}>
                      <Eye className="mr-2 size-4" aria-hidden="true" />
                      Ver detalhes
                    </DropdownMenuItem>
                  ) : null}
                  <DropdownMenuItem onClick={() => onEdit(supplier)}>
                    <Edit className="mr-2 size-4" aria-hidden="true" />
                    Editar
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    className="text-destructive focus:text-destructive"
                    onClick={() => onDelete(supplier)}
                  >
                    <Trash2 className="mr-2 size-4" aria-hidden="true" />
                    Excluir
                  </DropdownMenuItem>
                </TableRowActionsMenu>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
});
