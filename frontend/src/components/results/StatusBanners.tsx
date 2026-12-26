import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { BannerMessage } from "@/types/ui";

const TONE = {
  error: {
    icon: AlertCircle,
    className: "border-destructive/40 bg-destructive/5 text-destructive",
  },
  warning: {
    icon: AlertTriangle,
    className: "border-warning/40 bg-warning/5 text-warning",
  },
  success: {
    icon: CheckCircle2,
    className: "border-success/40 bg-success/5 text-success",
  },
  info: {
    icon: Info,
    className: "border-border bg-card text-foreground",
  },
} as const;

function AutoDismiss({ banner, onDismiss }: { banner: BannerMessage; onDismiss: (id: string) => void }) {
  const dismiss = useRef(onDismiss);
  dismiss.current = onDismiss;
  useEffect(() => {
    if (banner.tone !== "info" && banner.tone !== "success") return;
    const timer = setTimeout(() => dismiss.current(banner.id), 4000);
    return () => clearTimeout(timer);
  }, [banner.id, banner.tone]);
  return null;
}

export function StatusBanners({
  banners,
  onDismiss,
}: {
  banners: BannerMessage[];
  onDismiss: (id: string) => void;
}) {
  if (banners.length === 0) return null;

  return (
    <div className="space-y-2" aria-live="polite">
      {banners.map((banner) => {
        const { icon: Icon, className } = TONE[banner.tone];
        return (
          <div
            key={banner.id}
            role={banner.tone === "error" ? "alert" : "status"}
            className={cn(
              "flex items-start gap-2.5 rounded-lg border px-3 py-2.5 text-xs leading-relaxed",
              className
            )}
          >
            <AutoDismiss banner={banner} onDismiss={onDismiss} />
            <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <p className="min-w-0 flex-1">{banner.text}</p>
            <Button
              type="button"
              variant="ghost"
              size="icon-xs"
              aria-label="Dismiss message"
              onClick={() => onDismiss(banner.id)}
              className="shrink-0 hover:bg-transparent"
            >
              <X />
            </Button>
          </div>
        );
      })}
    </div>
  );
}
