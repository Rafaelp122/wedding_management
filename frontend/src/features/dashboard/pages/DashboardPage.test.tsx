
import { describe, expect, it, beforeEach } from "vitest";
import { render, screen, waitFor, userEvent } from "@/test-utils";
import DashboardPage from "@/features/dashboard/pages/DashboardPage";

import { server } from "@/mocks/server";
import { http, HttpResponse } from "msw";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const mockNavigate = (globalThis as any).__MOCK_NAVIGATE__;

describe("DashboardPage", () => {
  beforeEach(() => {
    mockNavigate.mockReset();
    server.use(
      http.get("*/api/v1/dashboard/summary/", () => {
        return HttpResponse.json({
          pending_installments_7d: "0",
          urgent_tasks_count: 0,
          overdue_installments_amount: "0",
          overdue_installments_count: 0,
          pending_contracts_count: 0,
          critical_weddings: [],
        });
      }),
    );
  });

  it("shows loading skeletons initially", () => {
    render(<DashboardPage />);

    const skeletons = document.querySelectorAll("[class*='animate-pulse']");
    expect(skeletons.length).toBeGreaterThan(0);
  });

  it("renders dashboard after loading", async () => {
    render(<DashboardPage />);

    await waitFor(() => {
      expect(
        screen.getByText(/Aqui está o panorama financeiro e de eventos para hoje/i),
      ).toBeInTheDocument();
    });
  });

  it("shows year selector", async () => {
    render(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByText("Casamentos por Mês")).toBeInTheDocument();
    });

    const currentYear = new Date().getFullYear().toString();
    expect(screen.getByText(currentYear)).toBeInTheDocument();
  });

  it("shows stats cards after loading", async () => {
    render(<DashboardPage />);

    await waitFor(() => {
      expect(
        screen.getByText("Parcelas Vencidas"),
      ).toBeInTheDocument();
    });
  });

  it("shows chart and appointments sections", async () => {
    render(<DashboardPage />);

    await waitFor(() => {
      expect(
        screen.getByText("Casamentos por Mês"),
      ).toBeInTheDocument();
      expect(
        screen.getByText("Agenda"),
      ).toBeInTheDocument();
    });
  });

  it("shows error state when API fails", async () => {
    server.use(
      http.get("*/api/v1/weddings/lookup/", () =>
        HttpResponse.json({ detail: "Erro ao carregar painel" }, { status: 500 }),
      ),
    );

    render(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByText("Erro")).toBeInTheDocument();
      expect(
        screen.getByText("Erro ao carregar painel"),
      ).toBeInTheDocument();
    });
  });

  it("allows changing year with selector", async () => {
    render(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByText("Casamentos por Mês")).toBeInTheDocument();
    });

    const user = userEvent.setup();
    const prevBtn = screen.getByRole("button", { name: /ano anterior/i });
    await user.click(prevBtn);

    const lastYear = new Date().getFullYear() - 1;
    expect(screen.getByText(lastYear.toString())).toBeInTheDocument();
  });

  it("navigates directly to wedding detail page when selecting a wedding shortcut", async () => {
    render(<DashboardPage />);

    await waitFor(() => {
      expect(document.getElementById("wedding-filter")).toBeInTheDocument();
    });

    const trigger = document.getElementById("wedding-filter")!;
    const user = userEvent.setup();
    await user.click(trigger);

    const options = await screen.findAllByRole("option");
    expect(options.length).toBeGreaterThanOrEqual(1);
    await user.click(options[0]);

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith(
        expect.stringMatching(/^\/weddings\/[A-Za-z0-9_-]+$/),
      );
    });
  });
});
