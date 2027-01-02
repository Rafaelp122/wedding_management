import { memo } from "react";
import { MoreHorizontal } from "lucide-react";

import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import { formatCurrencyBR } from "@/lib/formatters";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  DELIVERY_STATUS_LABELS,
  DELIVERY_STATUS_STYLES,
  ITEM_STATUS_LABELS,
  ITEM_STATUS_STYLES,
  PROCUREMENT_STATUS_LABELS,
  PROCUREMENT_STATUS_OPTIONS,
  PROCUREMENT_STATUS_STYLES,
  SCOPE_STATUS_LABELS,
  SCOPE_STATUS_STYLES,
} from "@/features/logistics/constants";

export interface SupplyItemsTableViewProps {
  items: ItemOut[];
  onEdit: (item: ItemOut) => void;
  onDelete: (item: ItemOut) => void;
  onDiscard: (item: ItemOut) => void;
  onInclude: (item: ItemOut) => void;
  onStart: (item: ItemOut) => void;
  onComplete: (item: ItemOut) => void;
  onReopen: (item: ItemOut) => void;
  onRevertToPending: (item: ItemOut) => void;
  onDeliver: (item: ItemOut) => void;
  onReturn: (item: ItemOut) => void;
  onTransitionProcurement: (item: ItemOut, status: string) => void;
  onCreateExpense?: (item: ItemOut) => void;
}

function ItemActionsMenu({
  item,
  onEdit,
  onDelete,
  onDiscard,
  onInclude,
  onStart,
  onComplete,
  onReopen,
  onRevertToPending,
  onDeliver,
  onReturn,
  onTransitionProcurement,
  onCreateExpense,
}: Omit<SupplyItemsTableViewProps, "items"> & { item: ItemOut }) {
  const scope = item.scope_status || "INCLUDED";
  const delivery = item.delivery_status || "PENDING";
  const procurement = item.procurement_status || "CONTRATADO";
  const isDiscarded = scope === "DISCARDED";

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="size-8 shrink-0"
          aria-label="Ações do item"
        >
          <MoreHorizontal className="size-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {!isDiscarded ? (
          <>
            {item.acquisition_status === "PENDING" ? (
              <DropdownMenuItem onClick={() => onStart(item)}>
                Iniciar Aquisição
              </DropdownMenuItem>
            ) : null}
            {item.acquisition_status === "IN_PROGRESS" ? (
              <>
                <DropdownMenuItem onClick={() => onComplete(item)}>
                  Marcar como Concluído
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => onRevertToPending(item)}>
                  Voltar para Pendente
                </DropdownMenuItem>
              </>
            ) : null}
            {item.acquisition_status === "DONE" ? (
              <DropdownMenuItem onClick={() => onReopen(item)}>
                Reabrir Aquisição
              </DropdownMenuItem>
            ) : null}

            <DropdownMenuSub>
              <DropdownMenuSubTrigger>Alterar Cotação</DropdownMenuSubTrigger>
              <DropdownMenuSubContent>
                {PROCUREMENT_STATUS_OPTIONS.map((opt) => (
                  <DropdownMenuItem
                    key={opt.value}
                    disabled={opt.value === procurement}
                    onClick={() => onTransitionProcurement(item, opt.value)}
                  >
                    {opt.label}
                  </DropdownMenuItem>
                ))}
              </DropdownMenuSubContent>
            </DropdownMenuSub>

            {delivery === "PENDING" ? (
              <DropdownMenuItem onClick={() => onDeliver(item)}>
                Marcar como Entregue
              </DropdownMenuItem>
            ) : null}
            {delivery === "DELIVERED" ? (
              <DropdownMenuItem onClick={() => onReturn(item)}>
                Registrar Devolução
              </DropdownMenuItem>
            ) : null}

            {onCreateExpense && !item.contract && !item.expense ? (
              <DropdownMenuItem onClick={() => onCreateExpense(item)}>
                Criar despesa deste item
              </DropdownMenuItem>
            ) : null}

            <DropdownMenuSeparator />
          </>
        ) : null}

        {isDiscarded ? (
          <DropdownMenuItem onClick={() => onInclude(item)}>
            Reintegrar ao Escopo
          </DropdownMenuItem>
        ) : (
          <DropdownMenuItem onClick={() => onDiscard(item)}>
            Descartar do Escopo
          </DropdownMenuItem>
        )}

        <DropdownMenuSeparator />

        <DropdownMenuItem onClick={() => onEdit(item)}>Editar</DropdownMenuItem>
        <DropdownMenuItem
          className="text-destructive"
          onClick={() => onDelete(item)}
        >
          Excluir
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/**
 * Tabela responsiva de SupplyItem (Dumb, ADR-024).
 * Renderiza shadcn Table no desktop e cards compactos no mobile,
 * ocultando ações operacionais em itens descartados.
 */
export const SupplyItemsTableView = memo(function SupplyItemsTableView({
  items,
  ...actions
}: SupplyItemsTableViewProps) {
  return (
    <>
      <div className="md:hidden space-y-3">
        {items.map((item) => {
          const scope = item.scope_status || "INCLUDED";
          const delivery = item.delivery_status || "PENDING";
          const procurement = item.procurement_status || "CONTRATADO";
          const isDiscarded = scope === "DISCARDED";

          return (
            <div
              key={item.uuid}
              className={`rounded-lg border border-border bg-card p-4 space-y-3 ${isDiscarded ? "opacity-75 bg-muted/20" : ""}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <p className="font-medium text-sm text-foreground truncate">
                    {item.name}
                    <span className="ml-2 font-mono text-xs text-muted-foreground">
                      {item.quantity}x
                    </span>
                  </p>
                  {item.description ? (
                    <p className="text-xs text-muted-foreground line-clamp-2">
                      {item.description}
                    </p>
                  ) : null}
                  {(item.contract_name || item.expense_name || item.supplier_name) ? (
                    <p className="text-xs text-muted-foreground truncate">
                      {[
                        item.contract_name
                          ? `Contrato: ${item.contract_name}`
                          : item.expense_name
                            ? `Despesa: ${item.expense_name}`
                            : null,
                        item.supplier_name,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  ) : null}
                  {item.estimated_unit_price !== null &&
                  item.estimated_unit_price !== undefined ? (
                    <p className="text-[11px] text-muted-foreground font-mono">
                      Est.: R$ {formatCurrencyBR(Number(item.estimated_unit_price))}/un · Total est. R${" "}
                      {formatCurrencyBR(
                        Number(
                          item.estimated_total ??
                            Number(item.estimated_unit_price) * item.quantity,
                        ),
                      )}
                    </p>
                  ) : null}
                  {isDiscarded && item.rejection_reason ? (
                    <p className="text-xs text-rose-600 dark:text-rose-400">
                      Motivo: {item.rejection_reason}
                    </p>
                  ) : null}
                </div>
                <ItemActionsMenu item={item} {...actions} />
              </div>

              <div className="flex flex-wrap gap-1.5 pt-2 border-t border-border">
                <Badge
                  variant="outline"
                  className={`text-[10px] ${SCOPE_STATUS_STYLES[scope] || ""}`}
                >
                  {SCOPE_STATUS_LABELS[scope] || scope}
                </Badge>
                <Badge
                  variant="outline"
                  className={`text-[10px] ${PROCUREMENT_STATUS_STYLES[procurement] || ""}`}
                >
                  {PROCUREMENT_STATUS_LABELS[procurement] || procurement}
                </Badge>
                <Badge
                  className={`text-[10px] ${ITEM_STATUS_STYLES[item.acquisition_status] || ""}`}
                >
                  {ITEM_STATUS_LABELS[item.acquisition_status] ||
                    item.acquisition_status}
                </Badge>
                <Badge
                  variant="outline"
                  className={`text-[10px] ${DELIVERY_STATUS_STYLES[delivery] || ""}`}
                >
                  {DELIVERY_STATUS_LABELS[delivery] || delivery}
                </Badge>
              </div>
            </div>
          );
        })}
      </div>

      <div className="hidden md:block rounded-md border overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead className="text-xs">Item / Descrição</TableHead>
              <TableHead className="text-xs">Vínculo / Fornecedor</TableHead>
              <TableHead className="text-xs text-center w-16">Qtd</TableHead>
              <TableHead className="text-xs">Escopo</TableHead>
              <TableHead className="text-xs">Cotação</TableHead>
              <TableHead className="text-xs">Aquisição</TableHead>
              <TableHead className="text-xs">Entrega</TableHead>
              <TableHead className="w-10" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((item) => {
              const scope = item.scope_status || "INCLUDED";
              const delivery = item.delivery_status || "PENDING";
              const procurement = item.procurement_status || "CONTRATADO";
              const isDiscarded = scope === "DISCARDED";

              return (
                <TableRow
                  key={item.uuid}
                  className={isDiscarded ? "opacity-75 bg-muted/20" : undefined}
                >
                  <TableCell className="max-w-[260px]">
                    <div className="flex flex-col gap-0.5 min-w-0">
                      <span className="font-medium text-foreground truncate">
                        {item.name}
                      </span>
                      {item.description ? (
                        <span
                          className="text-xs text-muted-foreground truncate"
                          title={item.description}
                        >
                          {item.description}
                        </span>
                      ) : null}
                      {isDiscarded && item.rejection_reason ? (
                        <span className="text-xs text-rose-600 dark:text-rose-400">
                          Motivo: {item.rejection_reason}
                        </span>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[220px] text-xs text-muted-foreground">
                    {item.contract_name || item.expense_name || item.supplier_name ? (
                      <div className="flex flex-col min-w-0">
                        {item.contract_name ? (
                          <span className="truncate text-foreground font-medium">
                            Contrato: {item.contract_name}
                          </span>
                        ) : item.expense_name ? (
                          <span className="truncate text-foreground font-medium">
                            Despesa: {item.expense_name}
                          </span>
                        ) : null}
                        {item.supplier_name ? (
                          <span className="truncate">{item.supplier_name}</span>
                        ) : null}
                      </div>
                    ) : (
                      <span>—</span>
                    )}
                    {item.estimated_unit_price !== null &&
                    item.estimated_unit_price !== undefined ? (
                      <span
                        className="block truncate font-mono text-[11px] text-muted-foreground mt-0.5"
                        title="Estimativa de cotação (não altera o realizado financeiro)"
                      >
                        Est. R$ {formatCurrencyBR(Number(item.estimated_unit_price))}/un · R${" "}
                        {formatCurrencyBR(
                          Number(
                            item.estimated_total ??
                              Number(item.estimated_unit_price) * item.quantity,
                          ),
                        )}
                      </span>
                    ) : null}
                  </TableCell>
                  <TableCell className="text-center font-mono text-sm">
                    {item.quantity}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-[11px] ${SCOPE_STATUS_STYLES[scope] || ""}`}
                    >
                      {SCOPE_STATUS_LABELS[scope] || scope}
                    </Badge>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-[11px] ${PROCUREMENT_STATUS_STYLES[procurement] || ""}`}
                    >
                      {PROCUREMENT_STATUS_LABELS[procurement] || procurement}
                    </Badge>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      className={`text-[11px] ${ITEM_STATUS_STYLES[item.acquisition_status] || ""}`}
                    >
                      {ITEM_STATUS_LABELS[item.acquisition_status] ||
                        item.acquisition_status}
                    </Badge>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-[11px] ${DELIVERY_STATUS_STYLES[delivery] || ""}`}
                    >
                      {DELIVERY_STATUS_LABELS[delivery] || delivery}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <ItemActionsMenu item={item} {...actions} />
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
    </>
  );
});
