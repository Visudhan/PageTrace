import { RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { ConnectionState } from "@/types/ui";

const LABELS: Record<ConnectionState, string> = {
  online: "Local backend online",
  checking: "Checking backend",
  offline: "Backend offline",
};

export function ConnectionBadge({
  connection,
  onRetry,
}: {
  connection: ConnectionState;
  onRetry: () => void;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "inline-flex items-center gap-2 rounded-md border px-2.5 py-1 text-xs font-medium",
        connection === "offline"
          ? "border-destructive/40 bg-destructive/10 text-destructive"
          : "bg-card text-muted-foreground"
      )}
    >
      <span
        aria-hidden="true"
        className={cn(
          "size-1.5 rounded-full",
          connection === "online" && "bg-success",
          connection === "checking" && "animate-pulse bg-warning",
          connection === "offline" && "bg-destructive"
        )}
      />
      <span className="hidden sm:inline">{LABELS[connection]}</span>
      <span className="sm:hidden">{connection}</span>
      {connection !== "online" && (
        <Button
          type="button"
          variant="ghost"
          size="icon-xs"
          aria-label="Recheck backend connection"
          onClick={onRetry}
        >
          <RefreshCw />
        </Button>
      )}
    </div>
  );
}
