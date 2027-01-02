import type { ReactNode } from "react";
import { useTheme } from "next-themes";
import { Sun, Moon } from "lucide-react";
import { Logo } from "@/components/logo";

const LANDING_URL =
  import.meta.env.VITE_LANDING_URL || "https://simaceito.rafaelpdev.com.br/";

interface AuthLayoutProps {
  children: ReactNode;
  heroQuote?: string;
  heroBadgeLabel?: string;
  heroBoxTitle?: string;
  heroBoxSubtitle?: string;
  heroBoxBadge?: string;
  heroBoxLeftLabel?: string;
  heroBoxLeftValue?: string;
  heroBoxRightLabel?: string;
  heroBoxRightValue?: string;
}

/**
 * Layout base das telas de autenticação.
 * Exibe painel lateral de marca apenas quando o conteúdo do hero é informado;
 * telas transacionais usam layout centralizado em coluna única.
 */
export function AuthLayout({
  children,
  heroQuote,
  heroBadgeLabel,
  heroBoxTitle,
  heroBoxSubtitle,
  heroBoxBadge,
  heroBoxLeftLabel,
  heroBoxLeftValue,
  heroBoxRightLabel,
  heroBoxRightValue,
}: AuthLayoutProps) {
  const { theme, setTheme } = useTheme();
  const hasHero = Boolean(heroQuote);
  const hasHeroBox = Boolean(heroBoxTitle);
  const currentYear = 2027;

  return (
    <div className="min-h-svh bg-background text-foreground flex flex-col">
      <header className="sticky top-0 z-30 h-16 shrink-0 border-b border-border bg-background/95 backdrop-blur-sm px-4 sm:px-8 flex items-center justify-between">
        <Logo
          href={LANDING_URL}
          iconClassName="size-8"
          textClassName="font-display font-bold text-lg tracking-tight text-foreground"
          className="gap-2.5"
        />

        <div className="flex items-center gap-2.5">
          <span
            className="text-xs font-medium text-muted-foreground hidden sm:inline"
            aria-hidden="true"
          >
            Tema
          </span>
          <button
            type="button"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            aria-label="Alternar tema"
            role="switch"
            aria-checked={theme === "dark"}
            className="relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full bg-muted border border-border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
          >
            <span
              className={`pointer-events-none inline-flex size-5 items-center justify-center rounded-full bg-card text-foreground shadow-sm transition-transform ${
                theme === "dark" ? "translate-x-5" : "translate-x-0.5"
              }`}
            >
              {theme === "dark" ? (
                <Moon className="size-3" aria-hidden="true" />
              ) : (
                <Sun className="size-3" aria-hidden="true" />
              )}
            </span>
          </button>
        </div>
      </header>

      {hasHero ? (
        <div className="flex-1 w-full grid grid-cols-1 lg:grid-cols-12">
          <main className="lg:col-span-5 flex flex-col justify-center px-6 sm:px-12 lg:px-16 py-10 sm:py-12 bg-background">
            {children}
          </main>

          <aside className="hidden lg:flex lg:col-span-7 bg-muted/40 border-l border-border flex-col justify-between p-12">
            <div />

            <div className="max-w-lg mx-auto space-y-8">
              <div className="space-y-3">
                {heroBadgeLabel ? (
                  <span className="text-xs font-semibold text-primary uppercase tracking-wider block">
                    {heroBadgeLabel}
                  </span>
                ) : null}
                <h2 className="font-display text-3xl xl:text-4xl text-foreground leading-tight font-semibold tracking-tight">
                  {heroQuote}
                </h2>
              </div>

              {hasHeroBox ? (
                <div className="bg-card rounded-xl border border-border p-5 space-y-4 shadow-soft text-left">
                  <div className="flex items-center justify-between gap-3 border-b border-border pb-3">
                    <div>
                      <h3 className="font-display font-semibold text-sm text-foreground">
                        {heroBoxTitle}
                      </h3>
                      {heroBoxSubtitle ? (
                        <p className="text-xs text-muted-foreground">
                          {heroBoxSubtitle}
                        </p>
                      ) : null}
                    </div>
                    {heroBoxBadge ? (
                      <span className="bg-secondary text-secondary-foreground text-xs px-2.5 py-0.5 rounded-full font-medium shrink-0">
                        {heroBoxBadge}
                      </span>
                    ) : null}
                  </div>

                  {heroBoxLeftLabel || heroBoxRightLabel ? (
                    <div className="grid grid-cols-2 gap-3">
                      <div className="bg-muted/50 p-3 rounded-lg border border-border">
                        <span className="text-xs text-muted-foreground block">
                          {heroBoxLeftLabel}
                        </span>
                        <span className="font-mono tabular-nums text-sm font-semibold text-foreground">
                          {heroBoxLeftValue}
                        </span>
                      </div>
                      <div className="bg-muted/50 p-3 rounded-lg border border-border">
                        <span className="text-xs text-muted-foreground block">
                          {heroBoxRightLabel}
                        </span>
                        <span className="font-mono tabular-nums text-sm font-semibold text-success-subtle-foreground">
                          {heroBoxRightValue}
                        </span>
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>

            <div className="text-xs text-muted-foreground">
              <span>© {currentYear} Sim, Aceito! Todos os direitos reservados.</span>
            </div>
          </aside>
        </div>
      ) : (
        <main className="flex-1 flex flex-col justify-center px-6 py-10 sm:py-16">
          <div className="w-full max-w-md mx-auto bg-card border border-border rounded-xl p-6 sm:p-8 shadow-soft">
            {children}
          </div>
        </main>
      )}
    </div>
  );
}
