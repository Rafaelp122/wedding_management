import { memo, useState } from "react";
import { Plus, Check } from "lucide-react";

import type { ItemOut } from "@/api/generated/v1/models/itemOut";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

import {
  ITEM_STATUS_STYLES,
  ITEM_STATUS_LABELS,
} from "@/features/logistics/constants";

export interface InlineItemData {
  name: string;
  quantity: number;
  acquisition_status: string;
}

export interface ContractItemsSectionViewProps {
  items: ItemOut[];
  isLoading: boolean;
  onAddItem: (data: InlineItemData, onDone: () => void) => void;
  isCreating: boolean;
}

export const ContractItemsSectionView = memo(function ContractItemsSectionView({
  items,
  isLoading,
  onAddItem,
  isCreating,
}: ContractItemsSectionViewProps) {
  const [showInlineForm, setShowInlineForm] = useState(false);
  const [inlineName, setInlineName] = useState("");
  const [inlineQty, setInlineQty] = useState(1);
  const [inlineStatus, setInlineStatus] = useState("PENDING");

  const handleAddItem = () => {
    if (!inlineName.trim()) return;
    onAddItem(
      {
        name: inlineName.trim(),
        quantity: inlineQty,
        acquisition_status: inlineStatus,
      },
      () => {
        setShowInlineForm(false);
        setInlineName("");
        setInlineQty(1);
        setInlineStatus("PENDING");
      },
    );
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <h4 className="text-sm font-semibold">Itens Vinculados</h4>
        <Button
          variant="outline"
          size="sm"
          className="h-7 text-xs"
          onClick={() => setShowInlineForm((prev) => !prev)}
        >
          <Plus className="size-3 mr-1" />
          Adicionar Item
        </Button>
      </div>

      {showInlineForm && (
        <div className="rounded-md border bg-muted/30 p-3 mb-3 space-y-3">
          <Input
            placeholder="Nome do item"
            value={inlineName}
            onChange={(e) => setInlineName(e.target.value)}
            className="h-8 text-sm"
          />
          <div className="flex gap-2">
            <div className="w-20">
              <Input
                type="number"
                min={1}
                value={inlineQty}
                onChange={(e) =>
                  setInlineQty(Math.max(1, Number(e.target.value) || 1))
                }
                className="h-8 text-sm"
              />
            </div>
            <Select value={inlineStatus} onValueChange={setInlineStatus}>
              <SelectTrigger className="h-8 text-sm flex-1">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="PENDING">Pendente</SelectItem>
                <SelectItem value="IN_PROGRESS">Em Andamento</SelectItem>
                <SelectItem value="DONE">Concluído</SelectItem>
              </SelectContent>
            </Select>
            <Button
              size="sm"
              className="h-8 text-xs"
              onClick={handleAddItem}
              disabled={isCreating || !inlineName.trim()}
            >
              <Check className="size-3 mr-1" />
              Salvar
            </Button>
          </div>
        </div>
      )}

      {isLoading ? (
        <Skeleton className="h-16 w-full" />
      ) : items.length === 0 ? (
        <p className="text-sm text-muted-foreground text-center py-3">
          Nenhum item vinculado a este contrato.
        </p>
      ) : (
        <div className="rounded-md border overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/50 hover:bg-muted/50">
                <TableHead className="h-9 px-3 text-xs">Item</TableHead>
                <TableHead className="h-9 px-3 text-xs text-center w-16">Qtd</TableHead>
                <TableHead className="h-9 px-3 text-xs text-right w-28">Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((item) => (
                <TableRow key={item.uuid}>
                  <TableCell className="px-3 py-2 truncate max-w-[200px]">{item.name}</TableCell>
                  <TableCell className="px-3 py-2 text-center">{item.quantity}</TableCell>
                  <TableCell className="px-3 py-2 text-right">
                    <Badge
                      className={`text-[10px] h-5 ${ITEM_STATUS_STYLES[item.acquisition_status] || ""}`}
                    >
                      {ITEM_STATUS_LABELS[item.acquisition_status] ||
                        item.acquisition_status}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
});
