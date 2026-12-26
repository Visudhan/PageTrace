import { cn } from "@/lib/utils";

export function BrandMark({
  collapsed = false,
  className,
}: {
  collapsed?: boolean;
  className?: string;
}) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div className="flex size-8 shrink-0 items-center justify-center rounded-md border bg-card text-primary shadow-xs">
        <svg
          width="19"
          height="19"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M6 3.5h8l4 4V18a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 18V5A1.5 1.5 0 0 1 6 3.5Z" />
          <path d="M14 3.5V8h4" />
          <path d="M8 12h7" />
          <path d="M8 15.5h4.5" />
        </svg>
      </div>
      {!collapsed && (
        <div className="min-w-0 leading-tight">
          <div className="text-sm font-semibold tracking-tight">PageTrace</div>
          <div className="text-[11px] text-muted-foreground">Local document search</div>
        </div>
      )}
    </div>
  );
}
