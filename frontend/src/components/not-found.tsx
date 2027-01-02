import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";

export default function NotFoundPage() {
  useDocumentTitle("Página não encontrada");
  const navigate = useNavigate();

  return (
    <div className="flex min-h-svh items-center justify-center px-4">
      <Card className="w-full max-w-lg text-center">
        <CardHeader>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
            Página não encontrada
          </h1>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <p className="text-sm text-muted-foreground">
            O endereço solicitado não existe ou foi removido.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3">
            <Button type="button" variant="outline" onClick={() => navigate(-1)}>
              <ArrowLeft className="mr-1.5 size-4" aria-hidden="true" />
              Voltar
            </Button>
            <Button asChild>
              <Link to="/dashboard">Ir para o painel</Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
