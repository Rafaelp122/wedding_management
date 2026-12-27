import { memo } from "react";
import { Eye, MoreHorizontal, Mail, MessageCircle, Paperclip } from "lucide-react";

import type { ContractOut } from "@/api/generated/v1/models/contractOut";
import { formatCurrencyBR, formatDateBR } from "@/lib/formatters";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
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
  CONTRACT_TYPE_LABELS,
  CONTRACT_TYPE_STYLES,
  STATUS_LABELS,
  STATUS_STYLES,
} from "@/features/contracts/constants";

export interface ContractsTableProps {
  contracts: ContractOut[];
  showWeddingColumn?: boolean;
  onViewDetails?: (contract: ContractOut) => void;
  onCancel?: (contract: ContractOut) => void;
  onDelete?: (contract: ContractOut) => void;
}

function getContractAmounts(contract: ContractOut) {
  return {
    baseAmount: Number(contract.base_amount ?? contract.total_amount ?? 0),
    addendumsTotal: Number(
      contract.addendums_total ?? contract.addendums_total_amount ?? 0,
    ),
    effectiveAmount: Number(
      contract.effective_amount ??
        contract.total_amount_with_addendums ??
        contract.total_amount ??
        0,
    ),
  };
}

function getCounterpartyLabel(contract: ContractOut): string {
  if (contract.contract_type === "PLANNER") {
    return "Assessoria";
  }
  return (
    contract.supplier_name ||
    (contract.supplier ? contract.supplier.substring(0, 8) : "—")
  );
}

/**
 * Tabela responsiva de contratos (Dumb, ADR-024).
 * Renderiza shadcn Table no desktop e cards compactos no mobile.
 */
export const ContractsTable = memo(function ContractsTable({
  contracts,
  showWeddingColumn = true,
  onViewDetails,
  onCancel,
  onDelete,
}: ContractsTableProps) {
  if (contracts.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-10 text-center">
        <p className="text-muted-foreground text-sm">
          Nenhum contrato encontrado com os filtros aplicados.
        </p>
      </div>
    );
  }

  const hasMenuActions = Boolean(onCancel || onDelete);
  const hasActions = Boolean(onViewDetails || hasMenuActions);

  return (
    <>
      <div className="md:hidden space-y-3">
        {contracts.map((contract) => {
          const { addendumsTotal, effectiveAmount } = getContractAmounts(contract);
          const contractType = contract.contract_type ?? "SUPPLIER";
          const weddingLabel =
            contract.wedding_name || contract.wedding.substring(0, 8);

          return (
            <div
              key={contract.uuid}
              className="rounded-lg border border-border bg-card p-4 space-y-3"
              onClick={() => onViewDetails?.(contract)}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge
                      variant="outline"
                      className={`text-[10px] ${CONTRACT_TYPE_STYLES[contractType] || ""}`}
                    >
                      {CONTRACT_TYPE_LABELS[contractType] || contractType}
                    </Badge>
                    <Badge
                      className={`text-[10px] ${STATUS_STYLES[contract.status] || ""}`}
                    >
                      {STATUS_LABELS[contract.status] || contract.status}
                    </Badge>
                    {contract.has_file ? (
                      <Paperclip
                        className="size-3.5 text-muted-foreground"
                        aria-label="Possui anexo"
                      />
                    ) : null}
                  </div>
                  <p className="font-medium text-sm text-foreground truncate">
                    {contract.name || contract.description || "Contrato"}
                  </p>
                  <p className="text-xs text-muted-foreground truncate">
                    {showWeddingColumn ? `${weddingLabel} · ` : ""}
                    {getCounterpartyLabel(contract)}
                  </p>
                </div>

                {hasMenuActions ? (
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="size-8 shrink-0"
                        aria-label="Ações do contrato"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <MoreHorizontal className="size-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent
                      align="end"
                      onClick={(e) => e.stopPropagation()}
                    >
                      {onViewDetails ? (
                        <DropdownMenuItem onClick={() => onViewDetails(contract)}>
                          Ver detalhes
                        </DropdownMenuItem>
                      ) : null}
                      {onCancel && contract.status !== "CANCELED" ? (
                        <DropdownMenuItem
                          className="text-destructive"
                          onClick={() => onCancel(contract)}
                        >
                          Cancelar contrato
                        </DropdownMenuItem>
                      ) : null}
                      {onDelete && contract.status !== "SIGNED" ? (
                        <DropdownMenuItem
                          className="text-destructive"
                          onClick={() => onDelete(contract)}
                        >
                          Excluir
                        </DropdownMenuItem>
                      ) : null}
                    </DropdownMenuContent>
                  </DropdownMenu>
                ) : null}
              </div>

              <div className="flex items-end justify-between gap-2 pt-2 border-t border-border">
                <div className="space-y-0.5">
                  <p className="text-[11px] text-muted-foreground">
                    Valor efetivo
                    {addendumsTotal > 0
                      ? ` (+ R$ ${formatCurrencyBR(addendumsTotal)} adit.)`
                      : ""}
                  </p>
                  <p className="text-sm font-semibold font-mono text-foreground">
                    R$ {formatCurrencyBR(effectiveAmount)}
                  </p>
                </div>
                {onViewDetails ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 text-xs shrink-0"
                    onClick={(e) => {
                      e.stopPropagation();
                      onViewDetails(contract);
                    }}
                  >
                    <Eye className="size-3.5 mr-1" />
                    Detalhes
                  </Button>
                ) : null}
              </div>

              {contract.has_linked_expense ? (
                <div className="flex items-center gap-2">
                  <Progress
                    value={contract.progress_percent ?? 0}
                    className="h-1.5 flex-1"
                  />
                  <span className="text-[11px] font-mono text-muted-foreground whitespace-nowrap">
                    {contract.progress_percent ?? 0}% pago
                  </span>
                </div>
              ) : null}
            </div>
          );
        })}
      </div>

      <div className="hidden md:block rounded-md border overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              {showWeddingColumn ? (
                <TableHead className="text-xs">Casamento</TableHead>
              ) : null}
              <TableHead className="text-xs">Contrato / Parte</TableHead>
              <TableHead className="text-xs">Tipo</TableHead>
              <TableHead className="text-xs text-right">Valor Base</TableHead>
              <TableHead className="text-xs text-right">Aditivos</TableHead>
              <TableHead className="text-xs text-right">Valor Efetivo</TableHead>
              <TableHead className="text-xs text-center">Status</TableHead>
              {hasActions ? (
                <TableHead className="text-xs text-right w-32">Ações</TableHead>
              ) : null}
            </TableRow>
          </TableHeader>
          <TableBody>
            {contracts.map((contract) => {
              const { baseAmount, addendumsTotal, effectiveAmount } =
                getContractAmounts(contract);
              const contractType = contract.contract_type ?? "SUPPLIER";
              const weddingLabel =
                contract.wedding_name || contract.wedding.substring(0, 8);

              return (
                <TableRow
                  key={contract.uuid}
                  className={
                    onViewDetails ? "cursor-pointer hover:bg-muted/30" : undefined
                  }
                  onClick={() => onViewDetails?.(contract)}
                >
                  {showWeddingColumn ? (
                    <TableCell className="font-medium text-foreground whitespace-nowrap">
                      {weddingLabel}
                    </TableCell>
                  ) : null}
                  <TableCell className="max-w-[260px]">
                    <div className="flex flex-col gap-0.5 min-w-0">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <span
                          className="font-medium text-foreground truncate"
                          title={contract.name || contract.description}
                        >
                          {contract.name || contract.description || "Contrato"}
                        </span>
                        {contract.has_file ? (
                          <Paperclip
                            className="size-3.5 text-muted-foreground shrink-0"
                            aria-label="Possui anexo"
                          />
                        ) : null}
                      </div>
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <span className="truncate">
                          {getCounterpartyLabel(contract)}
                        </span>
                        {contract.supplier_phone ? (
                          <a
                            href={`https://wa.me/55${contract.supplier_phone.replace(/\D/g, "")}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-emerald-600 hover:text-emerald-700 shrink-0"
                            aria-label="WhatsApp do fornecedor"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <MessageCircle className="size-3.5" />
                          </a>
                        ) : null}
                        {contract.supplier_email ? (
                          <a
                            href={`mailto:${contract.supplier_email}`}
                            className="text-blue-600 hover:text-blue-700 shrink-0"
                            aria-label="E-mail do fornecedor"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <Mail className="size-3.5" />
                          </a>
                        ) : null}
                      </div>
                      {contract.signed_date ? (
                        <span className="text-[11px] text-muted-foreground">
                          Assinado em {formatDateBR(contract.signed_date)}
                        </span>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-[11px] font-medium ${CONTRACT_TYPE_STYLES[contractType] || ""}`}
                    >
                      {CONTRACT_TYPE_LABELS[contractType] || contractType}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right font-mono text-sm whitespace-nowrap">
                    R$ {formatCurrencyBR(baseAmount)}
                  </TableCell>
                  <TableCell className="text-right font-mono text-sm whitespace-nowrap text-muted-foreground">
                    {addendumsTotal > 0
                      ? `+ R$ ${formatCurrencyBR(addendumsTotal)}`
                      : "R$ 0,00"}
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    <div className="font-semibold font-mono text-foreground">
                      R$ {formatCurrencyBR(effectiveAmount)}
                    </div>
                    {contract.has_linked_expense ? (
                      <div className="flex items-center justify-end gap-1.5 mt-1">
                        <Progress
                          value={contract.progress_percent ?? 0}
                          className="h-1.5 w-16"
                        />
                        <span className="text-[10px] font-mono text-muted-foreground">
                          {contract.progress_percent ?? 0}% pago
                        </span>
                      </div>
                    ) : null}
                  </TableCell>
                  <TableCell className="text-center whitespace-nowrap">
                    <Badge
                      className={`text-[11px] font-medium ${STATUS_STYLES[contract.status] || ""}`}
                    >
                      {STATUS_LABELS[contract.status] || contract.status}
                    </Badge>
                  </TableCell>
                  {hasActions ? (
                    <TableCell
                      className="text-right whitespace-nowrap"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <div className="inline-flex items-center gap-1">
                        {onViewDetails ? (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            className="h-7 text-xs"
                            onClick={() => onViewDetails(contract)}
                          >
                            <Eye className="size-3.5 mr-1" />
                            Detalhes
                          </Button>
                        ) : null}
                        {hasMenuActions ? (
                          <DropdownMenu>
                            <DropdownMenuTrigger asChild>
                              <Button
                                type="button"
                                variant="ghost"
                                size="icon"
                                className="size-7"
                                aria-label="Ações do contrato"
                              >
                                <MoreHorizontal className="size-4" />
                              </Button>
                            </DropdownMenuTrigger>
                            <DropdownMenuContent align="end">
                              {onCancel && contract.status !== "CANCELED" ? (
                                <DropdownMenuItem
                                  className="text-destructive"
                                  onClick={() => onCancel(contract)}
                                >
                                  Cancelar contrato
                                </DropdownMenuItem>
                              ) : null}
                              {onDelete && contract.status !== "SIGNED" ? (
                                <DropdownMenuItem
                                  className="text-destructive"
                                  onClick={() => onDelete(contract)}
                                >
                                  Excluir
                                </DropdownMenuItem>
                              ) : null}
                            </DropdownMenuContent>
                          </DropdownMenu>
                        ) : null}
                      </div>
                    </TableCell>
                  ) : null}
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
    </>
  );
});
