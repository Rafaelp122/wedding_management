import { memo } from "react";
import type { ClientOut } from "@/api/generated/v1/models/clientOut";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { formatDateBR } from "@/lib/formatters";
import { Pencil, Trash2, Mail, Phone } from "lucide-react";

interface ClientsTableProps {
  clients: ClientOut[];
  onEditClient: (client: ClientOut) => void;
  onDeleteClient: (client: ClientOut) => void;
  deletingClientUuid?: string | null;
}

/**
 * Componente de apresentação (Dumb) para tabela de clientes (ADR-024).
 */
export const ClientsTable = memo(function ClientsTable({
  clients,
  onEditClient,
  onDeleteClient,
  deletingClientUuid = null,
}: ClientsTableProps) {
  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40 hover:bg-muted/40">
            <TableHead>Nome</TableHead>
            <TableHead>CPF</TableHead>
            <TableHead>Contatos</TableHead>
            <TableHead>Observações</TableHead>
            <TableHead>Cadastrado em</TableHead>
            <TableHead className="text-right">Ações</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {clients.map((client) => (
            <TableRow key={client.uuid} data-testid={`client-row-${client.uuid}`}>
              <TableCell className="font-medium text-foreground">
                {client.name}
              </TableCell>
              <TableCell className="text-muted-foreground text-xs font-mono tabular-nums whitespace-nowrap">
                {client.cpf || "—"}
              </TableCell>
              <TableCell>
                <div className="flex flex-col gap-0.5 text-xs text-muted-foreground">
                  {client.email && (
                    <div className="flex items-center gap-1.5">
                      <Mail
                        className="size-3 shrink-0 text-muted-foreground/70"
                        aria-hidden="true"
                      />
                      <span className="truncate max-w-[200px]">{client.email}</span>
                    </div>
                  )}
                  {client.phone && (
                    <div className="flex items-center gap-1.5">
                      <Phone
                        className="size-3 shrink-0 text-muted-foreground/70"
                        aria-hidden="true"
                      />
                      <span className="font-mono tabular-nums whitespace-nowrap">
                        {client.phone}
                      </span>
                    </div>
                  )}
                  {!client.email && !client.phone && "—"}
                </div>
              </TableCell>
              <TableCell className="text-xs text-muted-foreground max-w-[250px] truncate">
                {client.notes || "—"}
              </TableCell>
              <TableCell className="text-xs text-muted-foreground whitespace-nowrap">
                {formatDateBR(client.created_at, {
                  day: "2-digit",
                  month: "2-digit",
                  year: "numeric",
                })}
              </TableCell>
              <TableCell className="text-right whitespace-nowrap">
                <div className="flex items-center justify-end gap-1">
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="size-8 text-muted-foreground hover:text-foreground"
                    onClick={() => onEditClient(client)}
                    aria-label={`Editar ${client.name}`}
                  >
                    <Pencil className="size-3.5" aria-hidden="true" />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="size-8 text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                    onClick={() => onDeleteClient(client)}
                    disabled={deletingClientUuid === client.uuid}
                    aria-label={`Excluir ${client.name}`}
                  >
                    <Trash2 className="size-3.5" aria-hidden="true" />
                  </Button>
                </div>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
});
