import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate, Link } from "react-router-dom";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";

import { useAuthStore } from "@/stores/authStore";
import { useAuthObtainToken } from "@/api/generated/v1/endpoints/auth/auth";
import { getApiErrorInfo, mapErrorsToForm } from "@/api/error-utils";
import type { TokenPayloadIn } from "@/api/generated/v1/models/tokenPayloadIn";
import type { TokenOut } from "@/api/generated/v1/models/tokenOut";
import { AuthObtainTokenBody } from "@/api/generated/v1/zod/auth/auth";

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
import { SocialButtons } from "./SocialButtons";

import type { ErrorType } from "@/api/api-client";
import type { AxiosResponse } from "axios";

const HAS_GOOGLE_OAUTH = Boolean(import.meta.env.VITE_GOOGLE_CLIENT_ID);

export function LoginForm() {
  const navigate = useNavigate();
  const login = useAuthStore((state) => state.login);
  const { mutate, isPending } = useAuthObtainToken<ErrorType>();

  const form = useForm<TokenPayloadIn>({
    resolver: zodResolver(AuthObtainTokenBody),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = (data: TokenPayloadIn) => {
    mutate(
      { data },
      {
        onSuccess: (response: AxiosResponse<TokenOut>) => {
          const { access, refresh, user } = response.data;
          if (access && refresh && user) {
            login(access, refresh, user);
            toast.success(`Olá, ${user.first_name}!`);
            navigate("/dashboard");
          }
        },
        onError: (error: ErrorType) => {
          const hasFieldErrors = mapErrorsToForm(error, form.setError);
          if (!hasFieldErrors) {
            const { message, code } = getApiErrorInfo(
              error,
              "E-mail ou senha incorretos.",
            );
            if (code === "email_not_verified") {
              toast.error("Sua conta ainda não foi ativada.", {
                action: {
                  label: "Ativar conta",
                  onClick: () =>
                    navigate(
                      `/verify-email-pending?email=${encodeURIComponent(data.email)}`,
                    ),
                },
              });
            } else if (code === "account_locked") {
              toast.error(message, {
                duration: 8000,
                description:
                  "Por motivos de segurança, aguarde o tempo indicado antes de tentar novamente.",
              });
            } else {
              toast.error(message);
            }
          }
        },
      },
    );
  };

  return (
    <div className="max-w-md w-full mx-auto space-y-6">
      <div className="space-y-1.5">
        <h1 className="font-display font-bold text-2xl sm:text-3xl text-foreground tracking-tight">
          Acesse sua conta
        </h1>
        <p className="text-sm text-muted-foreground">
          Entre com seu e-mail e senha para gerenciar os eventos da assessoria.
        </p>
      </div>

      <Form {...form}>
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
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

          <FormField
            control={form.control}
            name="password"
            render={({ field }) => (
              <FormItem>
                <div className="flex justify-between items-center">
                  <FormLabel>Senha</FormLabel>
                  <Link
                    to="/forgot-password"
                    className="text-xs font-medium text-primary hover:underline"
                  >
                    Esqueceu sua senha?
                  </Link>
                </div>
                <FormControl>
                  <PasswordInput
                    autoComplete="current-password"
                    maxLength={128}
                    placeholder="••••••••"
                    {...field}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          {/* TODO(#522): persistir duração da sessão no backend conforme "Lembrar de mim". */}
          <div className="flex items-center gap-2">
            <Checkbox id="rememberMe" />
            <label
              htmlFor="rememberMe"
              className="text-sm text-muted-foreground cursor-pointer"
            >
              Lembrar de mim neste dispositivo
            </label>
          </div>

          <Button type="submit" disabled={isPending} className="w-full">
            {isPending ? (
              <>
                <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
                Entrando...
              </>
            ) : (
              "Entrar"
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
        Ainda não tem conta?{" "}
        <Link
          to="/register"
          className="font-medium text-primary hover:underline"
        >
          Criar conta
        </Link>
      </p>
    </div>
  );
}
