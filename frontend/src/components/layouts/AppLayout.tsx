import { Separator } from "@/components/ui/separator";
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar";
import { Outlet, Link } from "react-router-dom";
import { ChevronRight, ChevronDown, Check } from "lucide-react";

import { AppSidebar } from "../app-sidebar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";
import { NotificationsDropdown } from "@/features/notifications/components/NotificationsDropdown";
import { useAppLayoutData } from "./useAppLayoutData";

export const AppLayout = () => {
  const {
    weddingUuid,
    wedding,
    isLoadingWedding,
    weddingsList,
    pageTitle,
  } = useAppLayoutData();

  return (
    <SidebarProvider>
      <AppSidebar />

      <SidebarInset className="flex flex-col h-svh overflow-hidden">
        <header className="shrink-0 flex h-16 items-center justify-between gap-3 border-b border-border px-4 sm:px-6 bg-card/85 backdrop-blur-md">
          <div className="flex items-center gap-3 min-w-0">
            <SidebarTrigger className="md:hidden shrink-0" />
            <Separator orientation="vertical" className="h-6 md:hidden shrink-0" />

            {weddingUuid ? (
              isLoadingWedding ? (
                <Skeleton className="h-6 w-40 sm:w-48" />
              ) : wedding ? (
                <nav
                  aria-label="Navegação estrutural"
                  className="flex items-center text-sm text-muted-foreground font-medium min-w-0"
                >
                  <Link
                    to="/weddings"
                    className="hover:text-foreground transition-colors shrink-0"
                  >
                    Casamentos
                  </Link>
                  <ChevronRight
                    className="size-4 mx-1.5 sm:mx-2 text-muted-foreground/60 shrink-0"
                    aria-hidden="true"
                  />
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <button
                        type="button"
                        aria-label={`Trocar casamento (${wedding.groom_name} & ${wedding.bride_name})`}
                        className="flex items-center gap-1 font-semibold text-primary hover:text-primary/80 cursor-pointer select-none transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 rounded min-w-0"
                      >
                        <span className="truncate max-w-[160px] sm:max-w-[280px]">
                          {wedding.groom_name} &amp; {wedding.bride_name}
                        </span>
                        <ChevronDown className="size-4 opacity-75 shrink-0" aria-hidden="true" />
                      </button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="start" className="w-60">
                      {weddingsList.map((w) => (
                        <DropdownMenuItem
                          key={w.uuid}
                          asChild
                          className={cn(
                            "cursor-pointer",
                            w.uuid === wedding.uuid &&
                              "bg-secondary text-secondary-foreground font-semibold",
                          )}
                        >
                          <Link
                            to={`/weddings/${w.uuid}`}
                            className="w-full flex justify-between items-center gap-2"
                          >
                            <span className="truncate">
                              {w.groom_name} &amp; {w.bride_name}
                            </span>
                            {w.uuid === wedding.uuid ? (
                              <Check className="size-4 text-primary shrink-0" aria-hidden="true" />
                            ) : null}
                          </Link>
                        </DropdownMenuItem>
                      ))}
                    </DropdownMenuContent>
                  </DropdownMenu>
                </nav>
              ) : (
                <span className="font-medium text-sm text-muted-foreground truncate">
                  {pageTitle}
                </span>
              )
            ) : (
              <span className="font-medium text-sm text-muted-foreground truncate">
                {pageTitle}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <NotificationsDropdown />
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 sm:p-6 md:p-8 bg-background min-h-0">
          <Outlet />
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
};
