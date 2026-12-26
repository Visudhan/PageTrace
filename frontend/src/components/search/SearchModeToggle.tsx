import type { SearchMode } from "@/types/ui";
import { cn } from "@/lib/utils";

export function SearchModeToggle({ mode, onChange }: {
  mode: SearchMode; onChange: (mode: SearchMode) => void;
}) {
  return <fieldset className="mx-auto flex w-fit max-w-full gap-1 rounded-lg border bg-muted p-1">
    <legend className="sr-only">Search mode</legend>
    {(["normal", "compare"] as const).map((value) => <label key={value}
      className={cn("cursor-pointer rounded-md px-3 py-2 text-xs font-medium transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring",
        mode === value ? "bg-card text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground")}>
      <input type="radio" name="search-mode" value={value} checked={mode === value}
        className="sr-only" onChange={() => onChange(value)} />
      {value === "normal" ? "Normal Search" : "Compare Retrieval"}
    </label>)}
  </fieldset>;
}
