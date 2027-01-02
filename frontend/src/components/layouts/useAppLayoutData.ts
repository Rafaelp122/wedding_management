import { useLocation } from "react-router-dom";
import { useWeddingsRead, useWeddingsList } from "@/api/generated/v1/endpoints/weddings/weddings";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";

const PAGE_TITLES: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/weddings": "Casamentos",
  "/clients": "Clientes",
  "/contracts": "Contratos",
  "/scheduler": "Cronograma Geral",
  "/suppliers": "Fornecedores",
  "/settings": "Configurações",
};

/**
 * Encapsula a detecção de rota, carregamento do casamento ativo (e lista do
 * switcher apenas quando o usuário abre o menu) e sincronia de `document.title`.
 */
export const useAppLayoutData = () => {
  const { pathname } = useLocation();

  const normalizedPath = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  const match = normalizedPath.match(/^\/weddings\/([^/]+)$/);
  const weddingUuid = match ? match[1] : null;

  const { data: weddingResponse, isLoading: isLoadingWedding } = useWeddingsRead(
    weddingUuid ?? "",
    { query: { enabled: !!weddingUuid } },
  );
  const wedding = weddingResponse?.data;

  const { data: weddingsListResponse } = useWeddingsList(
    { limit: 50 },
    { query: { enabled: !!weddingUuid } },
  );
  const weddingsList = weddingsListResponse?.data?.items ?? [];

  const pageTitle = normalizedPath.startsWith("/weddings/")
    ? "Detalhes do Casamento"
    : normalizedPath.startsWith("/suppliers/")
      ? "Detalhes do Fornecedor"
      : (PAGE_TITLES[normalizedPath] ?? "Painel");

  useDocumentTitle(
    normalizedPath.startsWith("/weddings/") && wedding
      ? `Casamento: ${wedding.groom_name} & ${wedding.bride_name}`
      : pageTitle,
  );

  return {
    weddingUuid,
    wedding,
    isLoadingWedding,
    weddingsList,
    pageTitle,
  };
};
