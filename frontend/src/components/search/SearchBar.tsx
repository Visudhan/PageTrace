import { useEffect, useRef, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUp, Loader2, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { MAX_TOP_K, MIN_TOP_K, MIN_COMPARE_CANDIDATES } from "@/lib/constants";

const K_OPTIONS = Array.from(
  { length: MAX_TOP_K - MIN_TOP_K + 1 },
  (_, index) => index + MIN_TOP_K
);

export function SearchBar({
  question,
  k,
  rerank,
  loading,
  hasDocuments,
  filterCount,
  onQuestionChange,
  onKChange,
  onRerankChange,
  onClearFilter,
  onSubmit,
  focusRef,
  compare = false,
}: {
  question: string;
  k: number;
  rerank: boolean;
  loading: boolean;
  hasDocuments: boolean;
  filterCount: number;
  onQuestionChange: (value: string) => void;
  onKChange: (value: number) => void;
  onRerankChange: (value: boolean) => void;
  onClearFilter: () => void;
  onSubmit: () => void;
  focusRef: React.RefObject<HTMLTextAreaElement | null>;
  compare?: boolean;
}) {
  const submitRef = useRef(onSubmit);
  submitRef.current = onSubmit;

  useEffect(() => {
    focusRef.current?.focus();
  }, [focusRef]);

  const canSubmit = question.trim().length > 0 && hasDocuments && !loading;

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (canSubmit) submitRef.current();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (canSubmit) submitRef.current();
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      aria-label="Search documents"
      className="rounded-xl border bg-card p-3 shadow-sm transition-colors focus-within:border-primary/60 sm:p-4"
    >
      <label htmlFor="question-input" className="sr-only">
        Search question
      </label>
      <Textarea
        id="question-input"
        ref={focusRef}
        value={question}
        onChange={(event) => onQuestionChange(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Ask a question about your PDFs…"
        rows={1}
        className="min-h-10 max-h-32 resize-y border-0 bg-transparent px-1 py-2 text-base leading-6 shadow-none focus-visible:ring-0 sm:text-sm"
      />

      {filterCount > 0 && (
        <div className="mb-2 flex items-center gap-2 px-1">
          <span className="rounded-md border bg-secondary px-2 py-0.5 text-[11px] text-secondary-foreground">
            Filtered to {filterCount} document{filterCount > 1 ? "s" : ""}
          </span>
          <button
            type="button"
            onClick={onClearFilter}
            className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            <X className="size-3" />
            Clear filter
          </button>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-2.5">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <Label htmlFor="top-k" className="text-xs text-muted-foreground">
              {compare ? "Candidates" : "Results"}
            </Label>
            <Select value={String(k)} onValueChange={(value) => onKChange(Number(value))}>
              <SelectTrigger id="top-k" size="sm" className="w-16 tabular">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {K_OPTIONS.filter((value) => !compare || value >= MIN_COMPARE_CANDIDATES).map((value) => (
                  <SelectItem key={value} value={String(value)} className="tabular">
                    {value}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {!compare && <div className="flex items-center gap-2">
            <Switch
              id="rerank-switch"
              checked={rerank}
              onCheckedChange={onRerankChange}
              aria-label="Re-rank results with cross-encoder"
            />
            <Label htmlFor="rerank-switch" className="text-xs text-muted-foreground">
              Re-rank
            </Label>
          </div>}
        </div>

        <div className="flex items-center gap-2">
          <Button type="submit" size="sm" disabled={!canSubmit} className="gap-1.5">
            {loading ? <Loader2 className="animate-spin" /> : <ArrowUp />}
            {loading ? "Searching" : "Search"}
          </Button>
        </div>
      </div>
      {!hasDocuments && <p className="mt-2 text-xs text-muted-foreground">Upload a PDF to search</p>}
      {compare && <p className="mt-2 text-xs leading-5 text-muted-foreground">One candidate pool, two rankings. Cross-encoder re-ranking is required.</p>}
    </form>
  );
}
