import { memo } from "react";
import type { WeddingParticipantOut } from "@/api/generated/v1/models/weddingParticipantOut";
import { EmptySectionState, SectionCard } from "@/components/layouts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Users,
  UserPlus,
  Trash2,
  Mail,
  Phone,
  FileCheck,
  ShieldCheck,
} from "lucide-react";

interface WeddingParticipantsSectionProps {
  participants?: WeddingParticipantOut[];
  onAddParticipant: () => void;
  onRemoveParticipant?: (participant: WeddingParticipantOut) => void;
  isRemoving?: boolean;
}

const ROLE_LABELS: Record<string, string> = {
  BRIDE: "Noiva",
  GROOM: "Noivo",
  FINANCIAL_PAYER: "Contratante Financeiro",
  LEGAL_REPRESENTATIVE: "Representante Legal",
  OTHER: "Outro Envolvido",
};

/**
 * Componente de apresentação (Dumb) para listagem e gestão visual dos participantes do evento.
 * Segue estritamente o padrão Smart/Dumb (ADR-024).
 */
export const WeddingParticipantsSection = memo(
  function WeddingParticipantsSection({
    participants = [],
    onAddParticipant,
    onRemoveParticipant,
    isRemoving = false,
  }: WeddingParticipantsSectionProps) {
    return (
      <SectionCard
        icon={Users}
        title="Participantes & Contratantes"
        count={participants.length}
        description="Pessoas e partes envolvidas diretamente no evento e contratação."
        headerAction={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onAddParticipant}
            className="w-full sm:w-auto gap-1.5"
          >
            <UserPlus className="size-4" aria-hidden="true" />
            Vincular Participante
          </Button>
        }
      >
        {participants.length === 0 ? (
          <EmptySectionState
            icon={Users}
            title="Nenhum participante adicional vinculado."
            description="Adicione noivos, pais ou contratantes financeiros responsáveis pelo evento."
            variant="compact"
          />
        ) : (
          <div className="grid grid-cols-1 gap-3">
            {participants.map((participant) => {
              const roleLabel =
                participant.role_display ||
                ROLE_LABELS[participant.role] ||
                participant.role;

              return (
                <div
                  key={participant.uuid}
                  className="flex flex-col justify-between p-3.5 rounded-lg border border-border bg-card hover:bg-muted/40 transition-colors gap-3"
                  data-testid={`participant-card-${participant.uuid}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-semibold text-sm text-foreground">
                          {participant.client_name}
                        </span>
                        <Badge variant="secondary" className="text-xs">
                          {roleLabel}
                        </Badge>
                        {participant.is_primary_signatory ? (
                          <Badge
                            variant="default"
                            className="text-[11px] gap-1"
                          >
                            <ShieldCheck className="size-3" aria-hidden="true" />
                            Signatário
                          </Badge>
                        ) : null}
                      </div>

                      {participant.client_cpf ? (
                        <div className="text-xs text-muted-foreground flex items-center gap-1">
                          <FileCheck className="size-3 text-muted-foreground/70" aria-hidden="true" />
                          <span>CPF: {participant.client_cpf}</span>
                        </div>
                      ) : null}
                    </div>

                    {onRemoveParticipant ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="size-8 text-muted-foreground hover:text-destructive shrink-0"
                        onClick={() => onRemoveParticipant(participant)}
                        disabled={isRemoving}
                        aria-label={`Remover ${participant.client_name}`}
                      >
                        <Trash2 className="size-4" aria-hidden="true" />
                      </Button>
                    ) : null}
                  </div>

                  {(participant.client_email ||
                    participant.client_phone ||
                    participant.notes) ? (
                    <div className="flex flex-col gap-1 text-xs text-muted-foreground border-t pt-2 border-border/60">
                      {participant.client_email ? (
                        <div className="flex items-center gap-1.5 truncate">
                          <Mail className="size-3.5 shrink-0 text-muted-foreground/70" aria-hidden="true" />
                          <span className="truncate">{participant.client_email}</span>
                        </div>
                      ) : null}
                      {participant.client_phone ? (
                        <div className="flex items-center gap-1.5">
                          <Phone className="size-3.5 shrink-0 text-muted-foreground/70" aria-hidden="true" />
                          <span>{participant.client_phone}</span>
                        </div>
                      ) : null}
                      {participant.notes ? (
                        <p className="text-[11px] italic text-muted-foreground/80 mt-1 line-clamp-2">
                          &quot;{participant.notes}&quot;
                        </p>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        )}
      </SectionCard>
    );
  },
);
