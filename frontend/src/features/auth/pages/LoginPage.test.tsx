import { describe, expect, it } from "vitest";
import { render, screen, waitFor, userEvent } from "@/test-utils";
import LoginPage from "@/features/auth/pages/LoginPage";
import { server } from "@/mocks/server";
import { getAuthObtainTokenMockHandler } from "@/api/generated/v1/endpoints/auth/auth.msw";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const mockNavigate = (globalThis as any).__MOCK_NAVIGATE__;

describe("LoginPage", () => {
  it("renders the login page layout with hero details, title and login form", () => {
    render(<LoginPage />);

    expect(document.title).toContain("Entrar");
    expect(
      screen.getByText(
        "Planejamento, contratos e financeiro em um só lugar.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Visão clara de cada evento")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Acesse sua conta" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Entrar" })).toBeInTheDocument();
  });

  it("submits login form and navigates to dashboard on success", async () => {
    const mockToken = {
      access: "access-token-123",
      refresh: "refresh-token-123",
      user: {
        id: 1,
        uuid: "00000000-0000-0000-0000-000000000001",
        first_name: "Helena",
        last_name: "Silva",
        email: "helena@simaceito.com",
      },
    };
    server.use(getAuthObtainTokenMockHandler(mockToken));

    render(<LoginPage />);

    const user = userEvent.setup();
    await user.type(
      screen.getByPlaceholderText("voce@assessoria.com"),
      "helena@simaceito.com",
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "senha123456");

    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/dashboard");
    });
  });
});
