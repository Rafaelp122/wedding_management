import { describe, expect, it } from "vitest";
import { render, screen, userEvent, waitFor } from "@/test-utils";
import { LoginForm } from "@/features/auth/components/LoginForm";
import { server } from "@/mocks/server";
import { getAuthObtainTokenMockHandler } from "@/api/generated/v1/endpoints/auth/auth.msw";
import type { TokenOut } from "@/api/generated/v1/models/tokenOut";
import { toast } from "sonner";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const mockNavigate = (globalThis as any).__MOCK_NAVIGATE__;

describe("LoginForm", () => {
  it("renders the login form", () => {
    render(<LoginForm />);

    expect(
      screen.getByRole("heading", { name: "Acesse sua conta" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("E-mail")).toBeInTheDocument();
    expect(screen.getByLabelText("Senha")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Entrar" })).toBeInTheDocument();
  });

  it("shows validation errors for empty fields", async () => {
    render(<LoginForm />);

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await screen.findByText(/invalid/i);
    expect(screen.getByText(/invalid email/i)).toBeInTheDocument();
  });

  it("allows typing email and password", async () => {
    render(<LoginForm />);

    const user = userEvent.setup();
    const emailInput = screen.getByPlaceholderText("voce@assessoria.com");
    const passwordInput = screen.getByPlaceholderText("••••••••");

    await user.type(emailInput, "admin@test.com");
    await user.type(passwordInput, "123456");

    expect(emailInput).toHaveValue("admin@test.com");
    expect(passwordInput).toHaveValue("123456");
  });

  it("submits and navigates on success", async () => {
    const mockToken: TokenOut = {
      access: "access-token-xyz",
      refresh: "refresh-token-xyz",
      user: {
        id: 1,
        uuid: "00000000-0000-0000-0000-000000000001",
        first_name: "Admin",
        last_name: "User",
        email: "admin@test.com",
      },
    };
    server.use(getAuthObtainTokenMockHandler(mockToken));

    render(<LoginForm />);

    const user = userEvent.setup();
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "admin@test.com",
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "12345678");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => {
      expect(toast.success).toHaveBeenCalledWith("Olá, Admin!");
      expect(mockNavigate).toHaveBeenCalledWith("/dashboard");
    });
  });

  it("shows error toast on login failure", async () => {
    const { http, HttpResponse } = await import("msw");
    server.use(
      http.post("*/api/v1/auth/token/", () =>
        HttpResponse.json({ detail: "Invalid credentials" }, { status: 401 }),
      ),
    );

    render(<LoginForm />);

    const user = userEvent.setup();
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "wrong@test.com",
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "wrongpass");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalled();
    });
  });

  it("offers email activation for an unverified account", async () => {
    const { http, HttpResponse } = await import("msw");
    server.use(
      http.post("*/api/v1/auth/token/", () =>
        HttpResponse.json(
          {
            detail: "Sua conta ainda não foi ativada.",
            code: "email_not_verified",
          },
          { status: 401 },
        ),
      ),
    );

    render(<LoginForm />);

    const user = userEvent.setup();
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "pending@test.com",
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "wrongpass");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith(
        "Sua conta ainda não foi ativada.",
        expect.objectContaining({
          action: expect.objectContaining({ label: "Ativar conta" }),
        }),
      );
    });
  });

  it("disables button during submit", async () => {
    const { http, HttpResponse } = await import("msw");
    let resolvePromise: () => void;
    const deferred = new Promise<void>((resolve) => {
      resolvePromise = resolve;
    });
    server.use(
      http.post("*/api/v1/auth/token/", async () => {
        await deferred;
        return HttpResponse.json({
          access: "at",
          refresh: "rt",
          user: { id: 1, first_name: "T", last_name: "User", email: "t@t.com" },
        });
      }),
    );

    render(<LoginForm />);

    const user = userEvent.setup();
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "admin@test.com",
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "12345678");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await screen.findByText("Entrando...");
    resolvePromise!();
  });

  it("displays security alert toast when account is locked", async () => {
    const { http, HttpResponse } = await import("msw");
    server.use(
      http.post("*/api/v1/auth/token/", () => {
        return HttpResponse.json(
          {
            detail:
              "Conta temporariamente bloqueada por excesso de tentativas. Tente novamente em 900 segundos.",
            code: "account_locked",
          },
          { status: 429 },
        );
      }),
    );

    render(<LoginForm />);
    const user = userEvent.setup();
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "locked@test.com",
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "wrongpass");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith(
        expect.stringContaining("Conta temporariamente bloqueada"),
        expect.objectContaining({
          description: expect.stringContaining("segurança"),
        }),
      );
    });
  });
});
