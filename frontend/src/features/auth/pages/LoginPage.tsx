import { AuthLayout } from "../components/AuthLayout";
import { LoginForm } from "../components/LoginForm";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";

export default function LoginPage() {
  useDocumentTitle("Entrar");

  return (
    <AuthLayout
      heroQuote="Planejamento, contratos e financeiro em um só lugar."
      heroBadgeLabel="Sim, Aceito!"
      heroBoxTitle="Visão clara de cada evento"
      heroBoxSubtitle="Prazos, fornecedores e pagamentos organizados"
      heroBoxBadge="Painel"
      heroBoxLeftLabel="Fluxo operacional"
      heroBoxLeftValue="Checklist e cronograma"
      heroBoxRightLabel="Controle financeiro"
      heroBoxRightValue="Orçamento e parcelas"
    >
      <LoginForm />
    </AuthLayout>
  );
}
