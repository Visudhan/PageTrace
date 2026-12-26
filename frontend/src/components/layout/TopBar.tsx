import { Menu, Moon, PanelRight, Sun } from "lucide-react";

import { ConnectionBadge } from "@/components/layout/ConnectionBadge";
import { Button } from "@/components/ui/button";
import { useTheme } from "@/hooks/useTheme";
import type { ConnectionState } from "@/types/ui";

export function TopBar({
  connection,
  onRetryHealth,
  onOpenMobileNav,
  showInspection,
  onToggleInspection,
}: {
  connection: ConnectionState;
  onRetryHealth: () => void;
  onOpenMobileNav: () => void;
  showInspection: boolean;
  onToggleInspection: () => void;
}) {
  const { resolvedTheme, setTheme } = useTheme();

  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b bg-background/95 px-3 sm:px-5">
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          className="lg:hidden"
          aria-label="Open navigation"
          onClick={onOpenMobileNav}
        >
          <Menu />
        </Button>
        <span className="text-sm font-medium tracking-tight"><span className="hidden sm:inline">Search workspace</span><span className="sm:hidden">PageTrace</span></span>
      </div>

      <div className="flex items-center gap-2">
        <ConnectionBadge connection={connection} onRetry={onRetryHealth} />
        <Button
          type="button"
          variant={showInspection ? "secondary" : "ghost"}
          size="sm"
          aria-pressed={showInspection}
          onClick={onToggleInspection}
          className="hidden gap-1.5 sm:inline-flex"
        >
          <PanelRight />
          <span>Inspect</span>
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label={
            resolvedTheme === "dark" ? "Switch to light mode" : "Switch to dark mode"
          }
          onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
        >
          {resolvedTheme === "dark" ? <Sun /> : <Moon />}
        </Button>
      </div>
    </header>
  );
}
