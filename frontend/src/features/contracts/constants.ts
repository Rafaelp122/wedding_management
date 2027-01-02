export const STATUS_STYLES: Record<string, string> = {
  DRAFT: "bg-muted text-muted-foreground border-border",
  PENDING: "bg-warning-subtle text-warning-subtle-foreground border-warning/25",
  SIGNED: "bg-success-subtle text-success-subtle-foreground border-success/25",
  CANCELED:
    "bg-destructive-subtle text-destructive-subtle-foreground border-destructive/25",
};

export const STATUS_LABELS: Record<string, string> = {
  DRAFT: "Rascunho",
  PENDING: "Pendente",
  SIGNED: "Assinado",
  CANCELED: "Cancelado",
};

export const CONTRACT_STATUS_OPTIONS = [
  { value: "DRAFT", label: "Rascunho" },
  { value: "PENDING", label: "Pendente" },
  { value: "SIGNED", label: "Assinado" },
  { value: "CANCELED", label: "Cancelado" },
] as const;

export const CONTRACT_TYPE_LABELS: Record<string, string> = {
  SUPPLIER: "Fornecedor",
  PLANNER: "Assessoria",
};

export const CONTRACT_TYPE_STYLES: Record<string, string> = {
  SUPPLIER:
    "bg-secondary text-secondary-foreground border-border",
  PLANNER:
    "bg-primary/10 text-primary border-primary/20",
};

export const CONTRACT_ALLOWED_FILE_ACCEPT = ".pdf,.png,.jpg,.jpeg";
export const CONTRACT_ALLOWED_FILE_HINT =
  "Formatos aceitos: PDF, PNG ou JPEG (máx. 10 MB)";
