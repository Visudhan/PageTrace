import { useId, useState } from "react";
import { ResultCard } from "@/components/results/ResultCard";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { compareRankings } from "@/lib/comparison";
import { formatLatency } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { SearchResponse } from "@/types/api";

export function ComparisonWorkspace({ response, question, latencyMs, onSelectResult }: {
  response: SearchResponse; question: string; latencyMs: number | null;
  onSelectResult: (chunkId: string) => void;
}) {
  const view = compareRankings(response);
  const wide = useMediaQuery("(min-width: 1024px)");
  const [tab, setTab] = useState<"original" | "final">("original");
  const [hovered, setHovered] = useState<string | null>(null);
  const [focused, setFocused] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const id = useId();
  const active = hovered ?? focused ?? selected;
  const columns = [
    { key: "original" as const, label: "Original semantic ranking", items: view.original },
    { key: "final" as const, label: "Cross-encoder re-ranked", items: view.final },
  ];

  return <section aria-label="Retrieval comparison" className="space-y-5">
    <div className="space-y-3">
      <h2 className="text-lg font-semibold tracking-tight">Compare retrieval</h2>
      {view.counts ? <>
        <dl aria-label="Comparison summary" className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-5">
          {[
            ["Candidates evaluated", String(view.counts.evaluated)],
            ["Promoted passages", String(view.counts.promoted)],
            ["Demoted passages", String(view.counts.demoted)],
            ["Unchanged passages", String(view.counts.unchanged)],
            ["Request latency", latencyMs === null ? "Not measured" : formatLatency(latencyMs)],
          ].map(([label, value]) => <div key={label} className="rounded-lg border bg-card px-3 py-2.5">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="mt-1 text-base font-semibold tabular">{value}</dd>
          </div>)}
        </dl>
        <p className="text-xs leading-5 text-muted-foreground">
          Both columns use the same {view.counts.evaluated} candidates from one request. Movement describes rank changes, not answer quality.
        </p>
      </> : <div role="status" aria-label="Comparison status" className="space-y-2 rounded-lg border border-warning/40 bg-warning/5 p-4 text-sm">
        <p className="font-semibold">{response.results.length ? "Re-ranking comparison unavailable" : "No candidates to compare"}</p>
        <p>{response.results.length ? view.reason : "Try another question or document filter. Re-ranking was not performed."}</p>
        <p className="text-xs text-muted-foreground">
          Returned passages: {response.results.length}
          {latencyMs !== null && ` · Request latency: ${formatLatency(latencyMs)}`}
        </p>
      </div>}
    </div>

    {!wide && <div role="tablist" aria-label="Comparison ranking" className="grid grid-cols-2 gap-1 rounded-lg border bg-muted p-1">
      {columns.map((column) => <button key={column.key} type="button" role="tab"
        id={`${id}-${column.key}-tab`} aria-controls={`${id}-${column.key}-panel`}
        aria-selected={tab === column.key} tabIndex={tab === column.key ? 0 : -1}
        onClick={() => setTab(column.key)}
        onKeyDown={(event) => {
          if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
          event.preventDefault();
          const next = event.key === "Home" ? "original" : event.key === "End" ? "final" : tab === "original" ? "final" : "original";
          setTab(next);
          document.getElementById(`${id}-${next}-tab`)?.focus();
        }}
        className={cn("rounded-md px-2 py-2.5 text-xs font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
          tab === column.key ? "bg-card shadow-xs" : "text-muted-foreground")}>
        {column.key === "original" ? "Semantic ranking" : "Re-ranked results"}
      </button>)}
    </div>}

    <div className={wide ? "grid grid-cols-2 items-start gap-5" : ""}>
      {columns.map((column) => <section key={column.key} id={`${id}-${column.key}-panel`}
        role={wide ? "region" : "tabpanel"}
        aria-label={wide ? column.label : undefined}
        aria-labelledby={wide ? undefined : `${id}-${column.key}-tab`}
        hidden={!wide && tab !== column.key}
        className="min-w-0 space-y-3">
        <h3 className="text-sm font-semibold">{column.label}</h3>
        {column.key === "final" && !view.successful
          ? <p className="rounded-xl border border-dashed p-5 text-sm leading-6 text-muted-foreground">No successful re-ranking to display. Semantic fallback is shown only in the original column.</p>
          : <ol className="space-y-3">
            {column.items.map((result) => <li key={result.chunk_id}
              onMouseEnter={() => setHovered(result.chunk_id)} onMouseLeave={() => setHovered(null)}
              onFocusCapture={() => setFocused(result.chunk_id)}
              onBlurCapture={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(null); }}
              onClick={() => setSelected(result.chunk_id)}>
              <ResultCard result={result} query={question} selected={selected === result.chunk_id}
                matched={active === result.chunk_id}
                comparison={{ order: column.key, successful: view.successful }}
                onSelect={() => {
                  setSelected(result.chunk_id);
                  onSelectResult(result.chunk_id);
                }} />
            </li>)}
          </ol>}
      </section>)}
    </div>
  </section>;
}
