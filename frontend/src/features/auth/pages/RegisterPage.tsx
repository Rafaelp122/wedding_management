import { AuthLayout } from "../components/AuthLayout";
import { RegisterForm } from "../components/RegisterForm";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";

export default function RegisterPage() {
  useDocumentTitle("Criar Conta");

  return (
    <AuthLayout
      heroQuote="Organize todos os casamentos da assessoria com clareza do início ao grande dia."
      heroBadgeLabel="Sim, Aceito!"
      heroBoxTitle="Pronto para começar"
      heroBoxSubtitle="Configure sua assessoria e cadastre o primeiro casal"
      heroBoxBadge="Gratuito"
      heroBoxLeftLabel="Planejamento"
      heroBoxLeftValue="Fases e marcos"
      heroBoxRightLabel="Fornecedores"
      heroBoxRightValue="Contratos e despesas"
    >
      <RegisterForm />
    </AuthLayout>
  );
}
