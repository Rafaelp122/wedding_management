import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { toast } from "sonner";
import { CheckCircle2, Loader2 } from "lucide-react";

import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { useAuthPasswordResetRequest } from "@/api/generated/v1/endpoints/auth/auth";
import { getApiErrorInfo } from "@/api/error-utils";
import type { PasswordResetRequestIn } from "@/api/generated/v1/models/passwordResetRequestIn";
import type { ErrorType } from "@/api/api-client";
import { AuthPasswordResetRequestBody } from "@/api/generated/v1/zod/auth/auth";

import { AuthLayout } from "../components/AuthLayout";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";

export function ForgotPasswordPage() {
  useDocumentTitle("Recuperar Senha");

  const [isSuccess, setIsSuccess] = useState(false);
  const { mutate, isPending } = useAuthPasswordResetRequest<ErrorType>();

  const form = useForm<PasswordResetRequestIn>({
    resolver: zodResolver(AuthPasswordResetRequestBody),
    defaultValues: { email: "" },
  });

  const onSubmit = (data: PasswordResetRequestIn) => {
    mutate(
      { data },
      {
        onSuccess: () => {
          setIsSuccess(true);
        },
        onError: (error: ErrorType) => {
          const { message } = getApiErrorInfo(
            error,
            "Ocorreu um erro ao processar sua solicitação.",
          );
          toast.error(message);
        },
      },
    );
  };

  return (
    <AuthLayout>
      <div className="space-y-6">
        <div className="space-y-1.5">
          <h1 className="font-display font-bold text-2xl text-foreground tracking-tight">
            Recuperar senha
          </h1>
          <p className="text-sm text-muted-foreground">
            Informe seu e-mail para receber o link de redefinição.
          </p>
        </div>

        {isSuccess ? (
          <div className="space-y-4">
            <Alert variant="success">
              <CheckCircle2 className="size-4" aria-hidden="true" />
              <AlertTitle>E-mail enviado</AlertTitle>
              <AlertDescription>
                Se o e-mail estiver cadastrado, enviaremos um link para redefinir sua senha em instantes.
              </AlertDescription>
            </Alert>
            <Button asChild className="w-full">
              <Link to="/login">Voltar ao login</Link>
            </Button>
          </div>
        ) : (
          <>
            <Form {...form}>
              <form
                onSubmit={form.handleSubmit(onSubmit)}
                className="space-y-4"
              >
                <FormField
                  control={form.control}
                  name="email"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>E-mail</FormLabel>
                      <FormControl>
                        <Input
                          type="email"
                          autoComplete="username"
                          placeholder="voce@assessoria.com"
                          {...field}
                        />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />

                <Button type="submit" disabled={isPending} className="w-full">
                  {isPending ? (
                    <>
                      <Loader2
                        className="mr-2 size-4 animate-spin"
                        aria-hidden="true"
                      />
                      Enviando...
                    </>
                  ) : (
                    "Enviar link de recuperação"
                  )}
                </Button>
              </form>
            </Form>

            <p className="text-center text-sm text-muted-foreground">
              Lembrou sua senha?{" "}
              <Link
                to="/login"
                className="font-medium text-primary hover:underline"
              >
                Voltar ao login
              </Link>
            </p>
          </>
        )}
      </div>
    </AuthLayout>
  );
}
