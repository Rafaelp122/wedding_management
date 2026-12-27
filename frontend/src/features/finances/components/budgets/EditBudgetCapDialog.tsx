import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Loader2 } from "lucide-react";

interface EditBudgetCapDialogProps {
  open: boolean;
  value: string;
  isSaving: boolean;
  onValueChange: (value: string) => void;
  onCancel: () => void;
  onSave: () => Promise<void> | void;
}

/**
 * Dialog apresentacional para edição do teto global do orçamento mestre.
 */
export function EditBudgetCapDialog({
  open,
  value,
  isSaving,
  onValueChange,
  onCancel,
  onSave,
}: EditBudgetCapDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) onCancel();
      }}
    >
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Editar Orçamento Total</DialogTitle>
          <DialogDescription>
            Ajuste o teto global estimado para este casamento.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-2 py-2">
          <Label htmlFor="budget-total-estimated">Teto estimado (R$)</Label>
          <Input
            id="budget-total-estimated"
            type="number"
            min="0"
            step="0.01"
            value={value}
            onChange={(e) => onValueChange(e.target.value)}
            placeholder="0.00"
          />
        </div>

        <DialogFooter className="gap-2 sm:gap-0">
          <Button
            type="button"
            variant="outline"
            onClick={onCancel}
            disabled={isSaving}
          >
            Cancelar
          </Button>
          <Button
            type="button"
            onClick={onSave}
            disabled={isSaving}
          >
            {isSaving ? <Loader2 className="mr-2 size-4 animate-spin" /> : null}
            Salvar Teto
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
