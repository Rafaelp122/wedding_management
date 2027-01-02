export const EVENT_TYPE_OPTIONS = [
  { value: "reuniao", label: "Reunião" },
  { value: "visita", label: "Visita Técnica" },
  { value: "degustacao", label: "Degustação" },
  { value: "outro", label: "Outro" },
] as const;

export const RECURRENCE_OPTIONS = [
  { value: "none", label: "Nenhuma" },
  { value: "semanal", label: "Semanal" },
  { value: "quinzenal", label: "Quinzenal" },
  { value: "mensal", label: "Mensal" },
] as const;

export const EVENT_LABELS: Record<string, string> = {
  reuniao: "Reunião",
  pagamento: "Pagamento",
  visita: "Visita Técnica",
  degustacao: "Degustação",
  outro: "Outro",
};

export const EVENT_COLORS: Record<string, string> = {
  reuniao: "#1D4ED8",
  pagamento: "#0F766E",
  visita: "#7C3AED",
  degustacao: "#B45309",
  outro: "#52525B",
};

export const TASK_PRIORITY_OPTIONS = [
  { value: "LOW", label: "Baixa" },
  { value: "MEDIUM", label: "Média" },
  { value: "HIGH", label: "Alta" },
  { value: "URGENT", label: "Urgente" },
] as const;
