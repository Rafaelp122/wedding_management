import { type Page, expect } from "@playwright/test";
import { ToastComponent } from "../components/toast.component";

const KPI_CARDS = [
  "Parcelas a Vencer",
  "Parcelas Vencidas",
  "Tarefas Atrasadas",
  "Contratos Pendentes",
] as const;

const KPI_VER_BUTTONS = ["Ver Parcelas", "Ver Parcelas", "Ver Tarefas", "Ver Contratos"];

export class DashboardPage {
  readonly toast: ToastComponent;

  constructor(private readonly page: Page) {
    this.toast = new ToastComponent(page);
  }

  async goto() {
    await this.page.goto("/dashboard");
    await this.page.waitForURL("**/dashboard");
  }

  async expectGreeting(name: string) {
    await expect(this.page.getByText(new RegExp(name, "i")).first()).toBeVisible();
  }

  async expectKpiCardsVisible() {
    for (const title of KPI_CARDS) {
      // Card titles are <p> elements, not headings (e.g. "Parcelas a Vencer (7d)")
      await expect(this.page.getByText(title, { exact: false }).first()).toBeVisible({
        timeout: 15_000,
      });
    }
  }

  async expectKpiValueRendered(cardLabel: string) {
    // Find the value sibling of the <p> label within the card (both are <p> elements)
    const label = this.page.getByText(cardLabel, { exact: false }).first();
    const valueElement = label.locator("..").locator("p").nth(1);
    await expect(valueElement).toHaveText(/^(?!\s*(--|—)\s*$).+/);
  }

  async expectChartVisible() {
    await expect(this.page.getByText("Casamentos por Mês")).toBeVisible({
      timeout: 15_000,
    });
    // Verify Recharts actually rendered an SVG
    await expect(this.page.locator(".recharts-surface").first()).toBeVisible();
  }

  async expectUpcomingInstallmentsVisible() {
    const card = this.page
      .locator("div.rounded-xl")
      .filter({
        has: this.page.getByRole("heading", { name: "Parcelas a Vencer" }),
      })
      .first();
    await expect(card).toBeVisible({ timeout: 15_000 });
    await expect(card.getByRole("button", { name: "7d" })).toBeVisible();
  }

  async expectInstallmentItemVisible() {
    const card = this.page
      .locator("div.rounded-xl")
      .filter({
        has: this.page.getByRole("heading", { name: "Parcelas a Vencer" }),
      })
      .first();
    await expect(card).toBeVisible({ timeout: 15_000 });
    const summaryText = card.getByText(/pendente[s]?/i).first();
    await expect(summaryText).toBeVisible();
    if ((await card.getByText(/Parcela #\d+/).count()) > 0) {
      await expect(card.getByText(/R\$/).first()).toBeVisible();
    }
  }

  async expectCriticalWeddingsVisible() {
    const heading = this.page.getByRole("heading", {
      name: "Casamentos que Precisam de Atenção",
    });
    await expect(heading).toBeVisible();
  }

  async clickFirstCriticalWedding() {
    const heading = this.page.getByRole("heading", {
      name: "Casamentos que Precisam de Atenção",
    });
    const card = this.page
      .locator("div.rounded-xl")
      .filter({ has: heading })
      .first();
    await card.getByRole("link", { name: /Ver detalhes/ }).first().click();
    await expect(this.page).toHaveURL(/\/weddings\/[\w-]+/);
  }

  async openFirstAvailableKpiSheet() {
    await this.expectKpiCardsVisible();
    for (const label of KPI_VER_BUTTONS) {
      const btn = this.page.getByRole("button", { name: label });
      if (await btn.count() > 0) {
        await btn.first().click();
        await expect(this.page.getByRole("dialog")).toBeVisible();
        return;
      }
    }
    throw new Error(
      'Nenhum botão "Ver" encontrado nos cards de KPI — seed data pode não ter dados suficientes',
    );
  }
}
