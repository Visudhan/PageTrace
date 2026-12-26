import { Clock, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatTimestamp } from "@/lib/format";
import type { HistoryEntry } from "@/types/ui";

export function SearchHistoryPanel({
  history,
  persist,
  onOpen,
  onClear,
}: {
  history: HistoryEntry[];
  persist: boolean;
  onOpen: (entry: HistoryEntry) => void;
  onClear: () => void;
}) {
  return (
    <section aria-label="Search history" className="space-y-1.5">
      <div className="flex items-center justify-between px-2">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
          History
        </h2>
        {history.length > 0 && (
          <Button
            type="button"
            variant="ghost"
            size="xs"
            onClick={onClear}
            className="h-5 gap-1 px-1.5 text-[11px] text-muted-foreground"
          >
            <Trash2 className="size-3" />
            Clear
          </Button>
        )}
      </div>

      {history.length === 0 ? (
        <p className="px-2 py-1 text-[11px] text-muted-foreground">
          No searches yet.
        </p>
      ) : (
        <div className="max-h-[24vh] space-y-0.5 overflow-y-auto pr-0.5">
          {history.map((entry) => (
            <button
              key={entry.id}
              type="button"
              onClick={() => onOpen(entry)}
              title={entry.question}
              className="flex w-full items-start gap-2 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-accent/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <Clock className="mt-0.5 size-3 shrink-0 text-muted-foreground" />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-xs">{entry.question}</span>
                <span className="text-[10px] text-muted-foreground tabular">
                  {formatTimestamp(entry.timestamp)} · k={entry.k}
                  {entry.mode === "compare" ? " · comparison" : entry.rerank ? " · re-ranking requested" : ""}
                </span>
              </span>
            </button>
          ))}
        </div>
      )}
      <p className="px-2 text-[10px] text-muted-foreground">
        {persist
          ? "Saved locally (question and filters only)"
          : "Session only · nothing stored"}
      </p>
    </section>
  );
}
