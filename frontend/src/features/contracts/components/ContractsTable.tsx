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
  const hasMenuActions = Boolean(onCancel || onDelete);
  const hasActions = Boolean(onViewDetails || hasMenuActions);

  const renderActionsMenu = (contract: ContractOut, buttonSize: string) => (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className={`${buttonSize} shrink-0`}
          aria-label="Ações do contrato"
          onClick={(e) => e.stopPropagation()}
        >
          <MoreHorizontal className="size-4" aria-hidden="true" />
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
  );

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
              className="rounded-lg border border-border bg-card p-4 space-y-3 cursor-pointer transition-colors hover:bg-muted/30"
              onClick={() => onViewDetails?.(contract)}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge
                      variant="outline"
                      className={`text-xs ${CONTRACT_TYPE_STYLES[contractType] || ""}`}
                    >
                      {CONTRACT_TYPE_LABELS[contractType] || contractType}
                    </Badge>
                    <Badge
                      variant="outline"
                      className={`text-xs ${STATUS_STYLES[contract.status] || ""}`}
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

                {hasMenuActions ? renderActionsMenu(contract, "size-8") : null}
              </div>

              <div className="flex items-end justify-between gap-2 pt-2 border-t border-border">
                <div className="space-y-0.5">
                  <p className="text-xs text-muted-foreground">
                    Valor efetivo
                    {addendumsTotal > 0
                      ? ` (+ R$ ${formatCurrencyBR(addendumsTotal)} adit.)`
                      : ""}
                  </p>
                  <p className="text-sm font-semibold font-mono tabular-nums text-foreground">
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
                    <Eye className="size-3.5 mr-1" aria-hidden="true" />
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
                  <span className="text-xs font-mono tabular-nums text-muted-foreground whitespace-nowrap">
                    {contract.progress_percent ?? 0}% pago
                  </span>
                </div>
              ) : null}
            </div>
          );
        })}
      </div>

      <div className="hidden md:block overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/40 hover:bg-muted/40">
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
                  tabIndex={onViewDetails ? 0 : undefined}
                  className={
                    onViewDetails
                      ? "cursor-pointer transition-colors hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                      : undefined
                  }
                  onClick={() => onViewDetails?.(contract)}
                  onKeyDown={(e) => {
                    if (
                      onViewDetails &&
                      e.target === e.currentTarget &&
                      (e.key === "Enter" || e.key === " ")
                    ) {
                      e.preventDefault();
                      onViewDetails(contract);
                    }
                  }}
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
                            className="text-success-subtle-foreground hover:text-success shrink-0"
                            aria-label="WhatsApp do fornecedor"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <MessageCircle className="size-3.5" aria-hidden="true" />
                          </a>
                        ) : null}
                        {contract.supplier_email ? (
                          <a
                            href={`mailto:${contract.supplier_email}`}
                            className="text-info-subtle-foreground hover:text-info shrink-0"
                            aria-label="E-mail do fornecedor"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <Mail className="size-3.5" aria-hidden="true" />
                          </a>
                        ) : null}
                      </div>
                      {contract.signed_date ? (
                        <span className="text-xs text-muted-foreground">
                          Assinado em {formatDateBR(contract.signed_date)}
                        </span>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-xs font-medium ${CONTRACT_TYPE_STYLES[contractType] || ""}`}
                    >
                      {CONTRACT_TYPE_LABELS[contractType] || contractType}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right font-mono tabular-nums text-sm whitespace-nowrap">
                    R$ {formatCurrencyBR(baseAmount)}
                  </TableCell>
                  <TableCell className="text-right font-mono tabular-nums text-sm whitespace-nowrap text-muted-foreground">
                    {addendumsTotal > 0
                      ? `+ R$ ${formatCurrencyBR(addendumsTotal)}`
                      : "R$ 0,00"}
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    <div className="font-semibold font-mono tabular-nums text-foreground">
                      R$ {formatCurrencyBR(effectiveAmount)}
                    </div>
                    {contract.has_linked_expense ? (
                      <div className="flex items-center justify-end gap-1.5 mt-1">
                        <Progress
                          value={contract.progress_percent ?? 0}
                          className="h-1.5 w-16"
                        />
                        <span className="text-xs font-mono tabular-nums text-muted-foreground">
                          {contract.progress_percent ?? 0}% pago
                        </span>
                      </div>
                    ) : null}
                  </TableCell>
                  <TableCell className="text-center whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-xs font-medium ${STATUS_STYLES[contract.status] || ""}`}
                    >
                      {STATUS_LABELS[contract.status] || contract.status}
                    </Badge>
                  </TableCell>
                  {hasActions ? (
                    <TableCell
                      className="text-right whitespace-nowrap"
                      onClick={(e) => e.stopPropagation()}
                      onKeyDown={(e) => e.stopPropagation()}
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
                            <Eye className="size-3.5 mr-1" aria-hidden="true" />
                            Detalhes
                          </Button>
                        ) : null}
                        {hasMenuActions ? renderActionsMenu(contract, "size-7") : null}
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
