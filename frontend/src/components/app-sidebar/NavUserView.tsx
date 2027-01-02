import { LogOut, User as UserIcon, Moon, Sun, MoreVertical, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  DropdownMenuLabel,
  DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu";
import type { UserDataOut } from "@/api/generated/v1/models/userDataOut";

export interface NavUserViewProps {
  user: UserDataOut;
  theme?: string;
  onToggleTheme: () => void;
  isCollapsed: boolean;
  onNavigate: (path: string) => void;
  onLogout: () => void;
}

export function NavUserView({
  user,
  theme,
  onToggleTheme,
  isCollapsed,
  onNavigate,
  onLogout,
}: NavUserViewProps) {
  const userInitials = [user.first_name?.[0], user.last_name?.[0]]
    .filter(Boolean)
    .join("")
    .toUpperCase();

  const ThemeMenuItem = (
    <DropdownMenuItem className="cursor-pointer gap-2" onClick={onToggleTheme}>
      {theme === "dark" ? (
        <>
          <Sun aria-hidden="true" className="size-4" />
          Modo Claro
        </>
      ) : (
        <>
          <Moon aria-hidden="true" className="size-4" />
          Modo Escuro
        </>
      )}
    </DropdownMenuItem>
  );

  if (isCollapsed) {
    return (
      <div className="flex flex-col items-center justify-center">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              className="size-10 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold shrink-0 border border-border cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label="Menu do usuário"
            >
              {userInitials || <UserIcon aria-hidden="true" className="size-4" />}
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" side="right" className="w-56">
            <DropdownMenuLabel className="font-normal">
              <div className="flex flex-col space-y-1">
                <p className="text-sm font-medium leading-none">
                  {user.first_name} {user.last_name}
                </p>
                <p className="text-xs leading-none text-muted-foreground">
                  {user.email}
                </p>
              </div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="cursor-pointer gap-2" onClick={() => onNavigate("/settings")}>
              <Settings aria-hidden="true" className="size-4" />
              Configurações
            </DropdownMenuItem>
            {ThemeMenuItem}
            <DropdownMenuSeparator />
            <DropdownMenuItem
              className="text-destructive focus:bg-destructive/10 focus:text-destructive cursor-pointer gap-2"
              onClick={onLogout}
            >
              <LogOut aria-hidden="true" className="size-4" />
              Sair
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    );
  }

  return (
    <div className="flex items-center justify-between gap-3 w-full">
      <div className="flex items-center gap-3 overflow-hidden">
        <div className="size-10 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold shrink-0 border border-border">
          {userInitials || <UserIcon aria-hidden="true" className="size-4" />}
        </div>
        <div className="flex flex-col overflow-hidden text-left">
          <span className="text-sm font-semibold text-foreground truncate leading-none font-display">
            {user.first_name} {user.last_name}
          </span>
          <span className="text-xs text-muted-foreground truncate mt-1.5 leading-none">
            {user.email}
          </span>
        </div>
      </div>

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="size-8 text-muted-foreground hover:text-foreground rounded-md cursor-pointer ml-auto focus-visible:ring-2 focus-visible:ring-ring shrink-0"
            aria-label="Menu do usuário"
          >
            <MoreVertical aria-hidden="true" className="size-4" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" side="top" className="w-48">
          <DropdownMenuItem className="cursor-pointer gap-2" onClick={() => onNavigate("/settings")}>
            <Settings aria-hidden="true" className="size-4" />
            Configurações
          </DropdownMenuItem>
          {ThemeMenuItem}
          <DropdownMenuSeparator />
          <DropdownMenuItem
            className="text-destructive focus:bg-destructive/10 focus:text-destructive cursor-pointer gap-2"
            onClick={onLogout}
          >
            <LogOut aria-hidden="true" className="size-4" />
            Sair
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}
