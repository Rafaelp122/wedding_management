import { describe, expect, it } from "vitest";
import { render, screen, userEvent, waitFor } from "@/test-utils";
import { RegisterForm } from "@/features/auth/components/RegisterForm";
import { server } from "@/mocks/server";
import { getAuthRegisterUserMockHandler } from "@/api/generated/v1/endpoints/auth/auth.msw";
import type { UserOut } from "@/api/generated/v1/models/userOut";
import { toast } from "sonner";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const mockNavigate = (globalThis as any).__MOCK_NAVIGATE__;

describe("RegisterForm", () => {
  it("renders the registration form", () => {
    render(<RegisterForm />);

    expect(
      screen.getByRole("heading", { name: "Criar conta" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Nome")).toBeInTheDocument();
    expect(screen.getByLabelText("Sobrenome")).toBeInTheDocument();
    expect(screen.getByLabelText("E-mail profissional")).toBeInTheDocument();
    expect(screen.getByLabelText("Nome da assessoria")).toBeInTheDocument();
    expect(screen.getByLabelText("Confirmar senha")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Criar conta" }),
    ).toBeInTheDocument();
  });

  it("has a link to login page", () => {
    render(<RegisterForm />);

    const loginLink = screen.getByRole("link", { name: "Entrar" });
    expect(loginLink).toBeInTheDocument();
    expect(loginLink).toHaveAttribute("href", "/login");
  });

  it("shows validation errors for empty fields", async () => {
    render(<RegisterForm />);

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Criar conta" }));

    await screen.findByText(/invalid email/i);
  });

  it("shows error when passwords do not match", async () => {
    render(<RegisterForm />);

    const user = userEvent.setup();
    await user.type(screen.getByPlaceholderText("Ana"), "Helena");
    await user.type(screen.getByPlaceholderText("Silva"), "Costa");
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "teste@test.com",
    );
    const passwordInputs = screen.getAllByPlaceholderText("••••••••");
    await user.type(passwordInputs[0], "12345678");
    await user.type(passwordInputs[1], "87654321");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Criar conta" }));

    expect(await screen.findByText("Senhas não conferem")).toBeInTheDocument();
  });

  it("allows typing all fields", async () => {
    render(<RegisterForm />);

    const user = userEvent.setup();
    const firstName = screen.getByPlaceholderText("Ana");
    const lastName = screen.getByPlaceholderText("Silva");
    const agency = screen.getByPlaceholderText("Nome da sua assessoria");
    const email = screen.getByPlaceholderText("voce@assessoria.com");
    const passwordInputs = screen.getAllByPlaceholderText("••••••••");

    await user.type(firstName, "Helena");
    await user.type(lastName, "Costa");
    await user.type(agency, "Aura Eventos");
    await user.type(email, "helena@simaceito.com");
    await user.type(passwordInputs[0], "12345678");
    await user.type(passwordInputs[1], "12345678");

    expect(firstName).toHaveValue("Helena");
    expect(lastName).toHaveValue("Costa");
    expect(agency).toHaveValue("Aura Eventos");
    expect(email).toHaveValue("helena@simaceito.com");
    expect(passwordInputs[0]).toHaveValue("12345678");
    expect(passwordInputs[1]).toHaveValue("12345678");
  });

  it("submits and navigates to pending verification on success", async () => {
    const mockUser: UserOut = {
      uuid: "abc-123",
      email: "joao@test.com",
      first_name: "João",
      last_name: "Silva",
      company_slug: "joao-silva",
    };
    server.use(getAuthRegisterUserMockHandler(mockUser));

    render(<RegisterForm />);

    const user = userEvent.setup();
    await user.type(screen.getByPlaceholderText("Ana"), "João");
    await user.type(screen.getByPlaceholderText("Silva"), "Silva");
    await user.type(
      screen.getByPlaceholderText("Nome da sua assessoria"),
      "Silva Eventos",
    );
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "joao@test.com",
    );
    const passwordInputs = screen.getAllByPlaceholderText("••••••••");
    await user.type(passwordInputs[0], "12345678");
    await user.type(passwordInputs[1], "12345678");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Criar conta" }));

    await waitFor(() => {
      expect(toast.success).toHaveBeenCalledWith(
        "Conta criada com sucesso! Verifique sua caixa de entrada para ativar a conta.",
      );
      expect(mockNavigate).toHaveBeenCalledWith(
        "/verify-email-pending?email=joao%40test.com",
      );
    });
  });

  it("shows error toast on registration failure", async () => {
    const { http, HttpResponse } = await import("msw");
    server.use(
      http.post("*/api/v1/auth/register/", () =>
        HttpResponse.json(
          { detail: "Este e-mail já está cadastrado em outra conta." },
          { status: 409 },
        ),
      ),
    );

    render(<RegisterForm />);

    const user = userEvent.setup();
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "existing@test.com",
    );
    const passwordInputs = screen.getAllByPlaceholderText("••••••••");
    await user.type(passwordInputs[0], "12345678");
    await user.type(passwordInputs[1], "12345678");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Criar conta" }));

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalled();
    });
  });

  it("disables button during submit", async () => {
    const { http, HttpResponse } = await import("msw");
    let resolvePromise: () => void;
    const deferred = new Promise<void>((resolve) => {
      resolvePromise = resolve;
    });
    server.use(
      http.post("*/api/v1/auth/register/", async () => {
        await deferred;
        return HttpResponse.json({
          uuid: "abc-123",
          email: "joao@test.com",
          first_name: "João",
          last_name: "Silva",
          company_slug: "joao-silva",
        });
      }),
    );

    render(<RegisterForm />);

    const user = userEvent.setup();
    await user.type(screen.getByPlaceholderText("Ana"), "João");
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "joao@test.com",
    );
    const passwordInputs = screen.getAllByPlaceholderText("••••••••");
    await user.type(passwordInputs[0], "12345678");
    await user.type(passwordInputs[1], "12345678");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Criar conta" }));

    await screen.findByText("Criando conta...");
    resolvePromise!();
  });
});
