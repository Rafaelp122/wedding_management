import { useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Loader2, Mail } from "lucide-react";
import { useAuthResendVerification } from "@/api/generated/v1/endpoints/auth/auth";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { AuthLayout } from "../components/AuthLayout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ErrorType } from "@/api/api-client";
import { getApiErrorInfo } from "@/api/error-utils";

export function VerifyEmailPendingPage() {
  useDocumentTitle("Ativação de Conta Pendente");
  const [searchParams] = useSearchParams();
  const [email, setEmail] = useState(searchParams.get("email") || "");

  const { mutate, isPending } = useAuthResendVerification<ErrorType>();

  const handleResend = () => {
    const normalizedEmail = email.trim();
    if (!normalizedEmail) return;
    mutate(
      { data: { email: normalizedEmail } },
      {
        onSuccess: () => {
          toast.success("Novo e-mail de confirmação enviado com sucesso!");
        },
        onError: (error) => {
          const { message } = getApiErrorInfo(error, "Erro ao reenviar e-mail.");
          toast.error(message);
        },
      },
    );
  };

  return (
    <AuthLayout>
      <div className="flex flex-col items-center justify-center space-y-5 text-center">
        <div className="bg-secondary p-4 rounded-full">
          <Mail className="size-8 text-primary" aria-hidden="true" />
        </div>

        <div className="space-y-1.5">
          <h1 className="font-display font-bold text-2xl text-foreground tracking-tight">
            Verifique seu e-mail
          </h1>
          <p className="text-sm text-muted-foreground">
            Enviamos um link de confirmação para{" "}
            <span className="font-medium text-foreground">
              {email || "seu endereço de e-mail"}
            </span>
            . Abra o e-mail para ativar sua conta.
          </p>
        </div>

        <div className="w-full space-y-3 pt-1">
          <div className="space-y-2 text-left">
            <Label htmlFor="verification-email">E-mail</Label>
            <Input
              id="verification-email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="voce@assessoria.com"
              autoComplete="email"
            />
          </div>
          <Button
            type="button"
            onClick={handleResend}
            disabled={!email.trim() || isPending}
            variant="outline"
            className="w-full"
          >
            {isPending ? (
              <>
                <Loader2
                  className="mr-2 size-4 animate-spin"
                  aria-hidden="true"
                />
                Reenviando...
              </>
            ) : (
              "Reenviar e-mail de ativação"
            )}
          </Button>

          <Button variant="ghost" className="w-full" asChild>
            <Link to="/login">
              <ArrowLeft className="mr-2 size-4" aria-hidden="true" />
              Voltar para o login
            </Link>
          </Button>
        </div>
      </div>
    </AuthLayout>
  );
}
