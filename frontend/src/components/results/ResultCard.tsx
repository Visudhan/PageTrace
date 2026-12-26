import { useId, useState } from "react";
import { ArrowUpRight, FileText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CopyPassageButton } from "@/components/source/CopyPassageButton";
import { PassageText } from "@/components/source/PassageText";
import { formatNumber, rankDelta } from "@/lib/format";
import { formatPassage } from "@/lib/passage";
import { cn } from "@/lib/utils";
import type { SearchResult } from "@/types/api";

export function ResultCard({ result, selected, onSelect, query = "", comparison, matched = false }: {
  result: SearchResult; selected: boolean; onSelect: () => void; query?: string;
  comparison?: { order: "original" | "final"; successful: boolean };
  matched?: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const passageId = useId();
  const delta = rankDelta(result.original_rank, result.rank);
  return (
    <article aria-label={`Result ${comparison?.order === "original" ? result.original_rank : result.rank}`}
      data-chunk-id={result.chunk_id} data-matched={matched || selected ? "true" : "false"} className={cn(
      "min-w-0 rounded-xl border bg-card p-4 shadow-xs transition-colors sm:p-5",
      selected ? "border-primary ring-2 ring-primary/20" : matched ? "border-primary/70 bg-accent/30 ring-2 ring-primary/10" : "hover:border-primary/40"
    )}>
      <button type="button" onClick={onSelect} aria-pressed={selected}
        aria-label={`Inspect ${result.filename}, page ${result.page}, ${comparison?.order === "original" ? `original result ${result.original_rank}` : `result ${result.rank}`}`}
        className="flex w-full min-w-0 items-start gap-2.5 rounded-md text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring">
        <FileText className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
        <span className="min-w-0 flex-1">
          <span className="block break-words text-sm font-semibold [overflow-wrap:anywhere]">{result.filename}</span>
          <span className="mt-1 block text-xs text-muted-foreground">Page {result.page} · {comparison ? comparison.order === "original" ? `Original #${result.original_rank}` : `Final #${result.rank}` : `Result #${result.rank}`}</span>
        </span>
        {selected && <span className="text-xs font-medium text-primary">Selected</span>}
        <ArrowUpRight className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
      </button>
      <p id={passageId} className={cn(
        "mt-3 whitespace-pre-wrap break-words text-sm leading-7 [overflow-wrap:anywhere]",
        !expanded && "line-clamp-4"
      )}>
        <PassageText text={formatPassage(result.text)} query={query} />
      </p>
      {comparison && <p className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground tabular">
        <span>Original rank #{result.original_rank}</span>
        <span>{comparison.successful ? `Final rank #${result.rank}` : "Final rank unavailable"}</span>
      </p>}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t pt-2">
        <div className="flex flex-wrap items-center gap-1">
          <Button type="button" variant="ghost" size="sm" className="h-8 px-2 text-xs"
            aria-expanded={expanded} aria-controls={passageId} onClick={() => setExpanded(!expanded)}>
            {expanded ? "Collapse" : "Expand"}
          </Button>
          <CopyPassageButton text={result.text} />
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground tabular">
          {(!comparison || comparison.successful) && result.original_rank !== result.rank && <Badge variant="outline"
            title={`Original rank #${result.original_rank} → final rank #${result.rank}`}
            className={delta.direction === "improved" ? "text-success" : "text-warning"}>{delta.label}</Badge>}
          <span title="Raw cosine distance; lower means closer">{comparison ? "Cosine distance" : "Distance"} {formatNumber(result.distance)}</span>
          {(!comparison || comparison.successful) && result.rerank_score !== null && <span title="Raw cross-encoder relevance score">{comparison ? "Cross-encoder score" : "Re-rank score"} {formatNumber(result.rerank_score)}</span>}
        </div>
      </div>
    </article>
  );
}
