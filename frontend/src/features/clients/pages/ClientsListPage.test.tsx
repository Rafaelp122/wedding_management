import { describe, it, expect } from "vitest";
import { render, screen, userEvent } from "@/test-utils";
import { http, HttpResponse } from "msw";
import { server } from "@/mocks/server";
import ClientsListPage from "./ClientsListPage";

describe("ClientsListPage (Smart Component)", () => {
  it("renderiza o cabeçalho, busca e estado vazio sem filtro", async () => {
    server.use(
      http.get("*/api/v1/clients/", () =>
        HttpResponse.json({ items: [], count: 0 }),
      ),
    );
    render(<ClientsListPage />);

    expect(
      await screen.findByRole("heading", { name: "Clientes" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /novo cliente/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByPlaceholderText(/buscar por nome, cpf ou e-mail/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Nenhum cliente cadastrado"),
    ).toBeInTheDocument();
  });

  it("diferencia estado vazio com filtro e pagina resultados", async () => {
    server.use(
      http.get("*/api/v1/clients/", ({ request }) => {
        const url = new URL(request.url);
        const q = url.searchParams.get("q");
        const offset = url.searchParams.get("offset");
        if (q) {
          return HttpResponse.json({ items: [], count: 0 });
        }
        return HttpResponse.json({
          items: [
            {
              uuid: offset === "10" ? "c-11" : "c-1",
              name: offset === "10" ? "Beatriz Costa" : "Ana Souza",
              cpf: "123.456.789-00",
              email: "ana@exemplo.com",
              phone: "(11) 99999-0000",
              notes: "",
              created_at: "2026-01-10T10:00:00Z",
              updated_at: "2026-01-10T10:00:00Z",
            },
          ],
          count: 11,
        });
      }),
    );

    render(<ClientsListPage />);
    expect(await screen.findByText("Ana Souza")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Próximo" }));
    expect(await screen.findByText("Beatriz Costa")).toBeInTheDocument();

    const searchInput = screen.getByPlaceholderText(/buscar por nome, cpf ou e-mail/i);
    await userEvent.type(searchInput, "Inexistente");
    expect(
      await screen.findByText("Nenhum cliente encontrado"),
    ).toBeInTheDocument();
  });
});
