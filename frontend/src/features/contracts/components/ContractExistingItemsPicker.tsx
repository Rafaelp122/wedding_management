import { memo } from "react";
import { Link2 } from "lucide-react";

import type { ItemOut } from "@/api/generated/v1/models/itemOut";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import {
  PROCUREMENT_STATUS_LABELS,
  PROCUREMENT_STATUS_STYLES,
} from "@/features/logistics/constants";

export interface ContractExistingItemsPickerProps {
  items: ItemOut[];
  selectedUuids: string[];
  onChange: (uuids: string[]) => void;
}

/**
 * Seletor de itens logísticos ainda sem contrato (Dumb, ADR-024).
 * Permite vincular itens pré-existentes diretamente ao criar um novo contrato.
 */
export const ContractExistingItemsPicker = memo(
  function ContractExistingItemsPicker({
    items,
    selectedUuids,
    onChange,
  }: ContractExistingItemsPickerProps) {
    if (items.length === 0) {
      return null;
    }

    const selectedSet = new Set(selectedUuids);

    const toggleItem = (uuid: string, checked: boolean) => {
      if (checked) {
        onChange(selectedSet.has(uuid) ? selectedUuids : [...selectedUuids, uuid]);
      } else {
        onChange(selectedUuids.filter((id) => id !== uuid));
      }
    };

    return (
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <Link2 className="size-4 text-muted-foreground" aria-hidden="true" />
            <span className="text-sm font-medium">
              Vincular Itens Existentes (Logística)
            </span>
          </div>
          {selectedUuids.length > 0 ? (
            <span className="text-xs font-medium text-primary">
              {selectedUuids.length} selecionado(s)
            </span>
          ) : null}
        </div>
        <p className="text-[11px] text-muted-foreground">
          Selecione itens já cadastrados sem contrato para vinculá-los a este
          contrato sem recadastrar.
        </p>

        <div className="max-h-40 overflow-y-auto rounded-md border divide-y divide-border">
          {items.map((item) => {
            const isChecked = selectedSet.has(item.uuid);
            const procurement = item.procurement_status || "A_COTAR";
            const checkboxId = `existing-item-${item.uuid}`;

            return (
              <label
                key={item.uuid}
                htmlFor={checkboxId}
                className="flex items-center justify-between gap-3 px-3 py-2 text-sm cursor-pointer hover:bg-muted/40"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <Checkbox
                    id={checkboxId}
                    checked={isChecked}
                    onCheckedChange={(v) => toggleItem(item.uuid, Boolean(v))}
                  />
                  <span className="truncate font-medium text-foreground">
                    {item.name}
                  </span>
                  <span className="font-mono text-xs text-muted-foreground shrink-0">
                    {item.quantity}x
                  </span>
                </div>
                <Badge
                  variant="outline"
                  className={`text-[10px] shrink-0 ${PROCUREMENT_STATUS_STYLES[procurement] || ""}`}
                >
                  {PROCUREMENT_STATUS_LABELS[procurement] || procurement}
                </Badge>
              </label>
            );
          })}
        </div>
      </div>
    );
  },
);
