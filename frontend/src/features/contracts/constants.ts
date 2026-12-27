export const STATUS_STYLES: Record<string, string> = {
  DRAFT: "bg-gray-100 text-gray-700",
  PENDING: "bg-yellow-100 text-yellow-800",
  SIGNED: "bg-green-100 text-green-800",
  CANCELED: "bg-red-100 text-red-800",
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
