import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate, Link } from "react-router-dom";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";
import { z } from "zod";

import { useAuthRegisterUser } from "@/api/generated/v1/endpoints/auth/auth";
import { getApiErrorInfo, mapErrorsToForm } from "@/api/error-utils";
import { AuthRegisterUserBody } from "@/api/generated/v1/zod/auth/auth";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { PasswordInput } from "./PasswordInput";
import { PasswordStrengthMeter } from "./PasswordStrengthMeter";
import { SocialButtons } from "./SocialButtons";

import type { ErrorType } from "@/api/api-client";

const HAS_GOOGLE_OAUTH = Boolean(import.meta.env.VITE_GOOGLE_CLIENT_ID);

const RegisterFormSchema = AuthRegisterUserBody.extend({
  confirm_password: z.string().min(1, "Confirme sua senha"),
}).refine((data) => data.password === data.confirm_password, {
  message: "Senhas não conferem",
  path: ["confirm_password"],
});

type RegisterFormData = z.infer<typeof RegisterFormSchema>;

export function RegisterForm() {
  const navigate = useNavigate();
  const { mutate, isPending } = useAuthRegisterUser<ErrorType>();

  const form = useForm({
    resolver: zodResolver(RegisterFormSchema),
    defaultValues: {
      email: "",
      password: "",
      confirm_password: "",
      first_name: "",
      last_name: "",
      company_name: "",
    },
  });

  const passwordValue = useWatch({ control: form.control, name: "password" });

  const onSubmit = (data: RegisterFormData) => {
    // eslint-disable-next-line @typescript-eslint/no-unused-vars
    const { confirm_password, ...payload } = data;
    mutate(
      { data: payload },
      {
        onSuccess: () => {
          toast.success(
            "Conta criada com sucesso! Verifique sua caixa de entrada para ativar a conta.",
          );
          navigate(
            `/verify-email-pending?email=${encodeURIComponent(data.email)}`,
          );
        },
        onError: (error: ErrorType) => {
          const hasFieldErrors = mapErrorsToForm(error, form.setError);
          if (!hasFieldErrors) {
            const { message } = getApiErrorInfo(
              error,
              "Erro ao criar conta. Verifique os dados e tente novamente.",
            );
            toast.error(message);
          }
        },
      },
    );
  };

  return (
    <div className="max-w-md w-full mx-auto space-y-6">
      <div className="space-y-1.5">
        <h1 className="font-display font-bold text-2xl sm:text-3xl text-foreground tracking-tight">
          Criar conta
        </h1>
        <p className="text-sm text-muted-foreground">
          Cadastre sua assessoria. Enviaremos um link por e-mail para ativar o acesso.
        </p>
      </div>

      <Form {...form}>
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <FormField
              control={form.control}
              name="first_name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Nome</FormLabel>
                  <FormControl>
                    <Input placeholder="Ana" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="last_name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Sobrenome</FormLabel>
                  <FormControl>
                    <Input placeholder="Silva" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          </div>

          <FormField
            control={form.control}
            name="email"
            render={({ field }) => (
              <FormItem>
                <FormLabel>E-mail profissional</FormLabel>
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

          <FormField
            control={form.control}
            name="company_name"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Nome da assessoria</FormLabel>
                <FormControl>
                  <Input placeholder="Nome da sua assessoria" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="password"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Senha</FormLabel>
                <FormControl>
                  <PasswordInput
                    autoComplete="new-password"
                    maxLength={128}
                    placeholder="••••••••"
                    {...field}
                  />
                </FormControl>
                <PasswordStrengthMeter password={passwordValue} />
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="confirm_password"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Confirmar senha</FormLabel>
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

          {/* TODO(#522): validar aceite obrigatório e vincular aos Termos de Uso e Privacidade. */}
          <div className="flex items-start gap-2">
            <Checkbox id="agreeTerms" className="mt-0.5" />
            <label
              htmlFor="agreeTerms"
              className="text-xs text-muted-foreground leading-snug cursor-pointer"
            >
              Concordo com os Termos de Uso e a Política de Privacidade
            </label>
          </div>

          <Button type="submit" disabled={isPending} className="w-full">
            {isPending ? (
              <>
                <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
                Criando conta...
              </>
            ) : (
              "Criar conta"
            )}
          </Button>
        </form>
      </Form>

      {HAS_GOOGLE_OAUTH ? (
        <>
          <div className="relative flex py-1 items-center">
            <div className="flex-grow border-t border-border" />
            <span className="shrink mx-3 text-xs text-muted-foreground">
              ou continue com
            </span>
            <div className="flex-grow border-t border-border" />
          </div>

          <SocialButtons />
        </>
      ) : null}

      <p className="text-center text-sm text-muted-foreground">
        Já tem uma conta?{" "}
        <Link to="/login" className="font-medium text-primary hover:underline">
          Entrar
        </Link>
      </p>
    </div>
  );
}
