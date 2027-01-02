import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { toast } from "sonner";
import { AlertCircle, Loader2 } from "lucide-react";
import { z as zod } from "zod";

import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { useAuthPasswordResetConfirm } from "@/api/generated/v1/endpoints/auth/auth";
import { getApiErrorInfo } from "@/api/error-utils";
import type { ErrorType } from "@/api/api-client";

import { AuthLayout } from "../components/AuthLayout";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { PasswordInput } from "../components/PasswordInput";
import { PasswordStrengthMeter } from "../components/PasswordStrengthMeter";

const ResetPasswordFormSchema = zod
  .object({
    new_password: zod
      .string()
      .min(8, "A senha deve ter no mínimo 8 caracteres.")
      .max(128, "A senha não pode exceder 128 caracteres."),
    confirm_password: zod.string(),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "As senhas não coincidem.",
    path: ["confirm_password"],
  });

type ResetPasswordFormData = zod.infer<typeof ResetPasswordFormSchema>;

export function ResetPasswordPage() {
  useDocumentTitle("Redefinir Senha");

  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const uid = searchParams.get("uid");
  const token = searchParams.get("token");

  const { mutate, isPending } = useAuthPasswordResetConfirm<ErrorType>();

  const form = useForm<ResetPasswordFormData>({
    resolver: zodResolver(ResetPasswordFormSchema),
    defaultValues: { new_password: "", confirm_password: "" },
  });

  const newPasswordValue = useWatch({
    control: form.control,
    name: "new_password",
  });

  const isInvalidLink = !uid || !token;

  const onSubmit = (data: ResetPasswordFormData) => {
    if (isInvalidLink) return;

    mutate(
      {
        data: {
          uid,
          token,
          new_password: data.new_password,
        },
      },
      {
        onSuccess: () => {
          toast.success(
            "Sua senha foi redefinida com sucesso! Faça login para continuar.",
          );
          navigate("/login");
        },
        onError: (error: ErrorType) => {
          const { message } = getApiErrorInfo(error, "Erro ao redefinir senha.");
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
            Redefinir senha
          </h1>
          <p className="text-sm text-muted-foreground">
            Crie uma nova senha para acessar sua conta.
          </p>
        </div>

        {isInvalidLink ? (
          <div className="space-y-4">
            <Alert variant="destructive">
              <AlertCircle className="size-4" aria-hidden="true" />
              <AlertTitle>Link inválido</AlertTitle>
              <AlertDescription>
                O link de redefinição de senha é inválido ou expirou. Solicite um novo link.
              </AlertDescription>
            </Alert>
            <Button asChild className="w-full">
              <Link to="/forgot-password">Solicitar novo link</Link>
            </Button>
          </div>
        ) : (
          <Form {...form}>
            <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
              <FormField
                control={form.control}
                name="new_password"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Nova senha</FormLabel>
                    <FormControl>
                      <PasswordInput
                        autoComplete="new-password"
                        maxLength={128}
                        placeholder="••••••••"
                        {...field}
                      />
                    </FormControl>
                    <PasswordStrengthMeter password={newPasswordValue} />
                    <FormMessage />
                  </FormItem>
                )}
              />

              <FormField
                control={form.control}
                name="confirm_password"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Confirmar nova senha</FormLabel>
                    <FormControl>
                      <PasswordInput
                        autoComplete="new-password"
                        maxLength={128}
                        placeholder="••••••••"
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
                    Redefinindo...
                  </>
                ) : (
                  "Redefinir senha"
                )}
              </Button>
            </form>
          </Form>
        )}
      </div>
    </AuthLayout>
  );
}
