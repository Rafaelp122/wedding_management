import { memo, useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import type { TaskOut } from "@/api/generated/v1/models/taskOut";
import { FormDialog } from "@/components/form-dialog";
import { FormInput, FormSelect, FormTextarea } from "@/components/form-fields";
import {
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { TASK_PRIORITY_OPTIONS } from "../../constants";
import {
  createTaskSchema,
  type CreateTaskFormData,
} from "../../utils/validation";

export interface EditTaskDialogViewProps {
  task: TaskOut;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (data: CreateTaskFormData) => void;
  isPending: boolean;
}

/**
 * Formulário visual (Dumb) para edição de item do checklist operacional.
 */
export const EditTaskDialogView = memo(function EditTaskDialogView({
  task,
  open,
  onOpenChange,
  onSubmit,
  isPending,
}: EditTaskDialogViewProps) {
  const form = useForm<CreateTaskFormData>({
    resolver: zodResolver(createTaskSchema),
    defaultValues: {
      title: task.title,
      description: task.description ?? "",
      priority: task.priority ?? "MEDIUM",
      due_date: task.due_date ?? "",
    },
  });

  useEffect(() => {
    if (open) {
      form.reset({
        title: task.title,
        description: task.description ?? "",
        priority: task.priority ?? "MEDIUM",
        due_date: task.due_date ?? "",
      });
    }
  }, [task, open, form]);

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) {
      form.reset();
    }
    onOpenChange(nextOpen);
  };

  return (
    <FormDialog
      open={open}
      onOpenChange={handleOpenChange}
      title="Editar Item de Checklist"
      description="Atualize título, prazo, prioridade ou observações da tarefa."
      form={form}
      onSubmit={form.handleSubmit(onSubmit)}
      isPending={isPending}
      submitLabel="Salvar Alterações"
      maxWidth="480px"
    >
      <FormInput
        control={form.control}
        name="title"
        label="Título"
        placeholder="Ex: Degustação do bolo e doces"
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <FormSelect
          control={form.control}
          name="priority"
          label="Prioridade"
          items={TASK_PRIORITY_OPTIONS}
          getItemKey={(opt) => opt.value}
          getItemLabel={(opt) => opt.label}
          placeholder="Selecione"
        />

        <FormField
          control={form.control}
          name="due_date"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Prazo (Opcional)</FormLabel>
              <FormControl>
                <Input type="date" {...field} value={field.value ?? ""} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
      </div>

      <FormTextarea
        control={form.control}
        name="description"
        label="Descrição (Opcional)"
        placeholder="Detalhes ou orientações sobre este item..."
      />
    </FormDialog>
  );
});
