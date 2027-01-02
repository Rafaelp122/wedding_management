import { useEffect, useRef, useState } from "react";
import { useSearchParams, Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Loader2,
  XCircle,
} from "lucide-react";
import { useAuthVerifyEmail } from "@/api/generated/v1/endpoints/auth/auth";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { AuthLayout } from "../components/AuthLayout";
import { Button } from "@/components/ui/button";
import type { ErrorType } from "@/api/api-client";

export function VerifyEmailPage() {
  useDocumentTitle("Ativação de Conta");
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const uid = searchParams.get("uid");
  const token = searchParams.get("token");

  const hasAttempted = useRef(false);
  const [status, setStatus] = useState<
    "loading" | "success" | "error" | "invalid"
  >("loading");

  const { mutate } = useAuthVerifyEmail<ErrorType>();

  useEffect(() => {
    if (!uid || !token) {
      setStatus("invalid");
      return;
    }

    if (!hasAttempted.current) {
      hasAttempted.current = true;
      mutate(
        { data: { uid, token } },
        {
          onSuccess: () => {
            setStatus("success");
          },
          onError: () => {
            setStatus("error");
          },
        },
      );
    }
  }, [uid, token, mutate]);

  return (
    <AuthLayout>
      <div className="flex flex-col items-center justify-center space-y-5 text-center">
        {status === "loading" ? (
          <>
            <div className="bg-secondary p-4 rounded-full">
              <Loader2
                className="size-8 text-primary animate-spin"
                aria-hidden="true"
              />
            </div>
            <div className="space-y-1.5">
              <h1 className="font-display font-bold text-2xl text-foreground tracking-tight">
                Ativando sua conta...
              </h1>
              <p className="text-sm text-muted-foreground">
                Aguarde enquanto confirmamos seu link de ativação.
              </p>
            </div>
          </>
        ) : null}

        {status === "success" ? (
          <>
            <div className="bg-success-subtle p-4 rounded-full">
              <CheckCircle2
                className="size-8 text-success-subtle-foreground"
                aria-hidden="true"
              />
            </div>
            <div className="space-y-1.5">
              <h1 className="font-display font-bold text-2xl text-foreground tracking-tight">
                Conta ativada
              </h1>
              <p className="text-sm text-muted-foreground">
                Sua conta foi ativada com sucesso. Faça login para começar.
              </p>
            </div>
            <Button className="w-full" asChild>
              <Link to="/login">
                Ir para o login
                <ArrowRight className="ml-2 size-4" aria-hidden="true" />
              </Link>
            </Button>
          </>
        ) : null}

        {status === "error" || status === "invalid" ? (
          <>
            <div className="bg-destructive-subtle p-4 rounded-full">
              <XCircle
                className="size-8 text-destructive-subtle-foreground"
                aria-hidden="true"
              />
            </div>
            <div className="space-y-1.5">
              <h1 className="font-display font-bold text-2xl text-foreground tracking-tight">
                Erro na ativação
              </h1>
              <p className="text-sm text-muted-foreground">
                Link de verificação inválido ou expirado.
              </p>
            </div>
            <div className="w-full space-y-2">
              <Button
                type="button"
                variant="outline"
                className="w-full"
                onClick={() => navigate("/verify-email-pending")}
              >
                Reenviar e-mail de ativação
              </Button>
              <Button variant="ghost" className="w-full" asChild>
                <Link to="/login">
                  <ArrowLeft className="mr-2 size-4" aria-hidden="true" />
                  Voltar para o login
                </Link>
              </Button>
            </div>
          </>
        ) : null}
      </div>
    </AuthLayout>
  );
}
