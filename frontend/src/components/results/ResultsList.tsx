import { domAnimation, LazyMotion, useReducedMotion } from "framer-motion";
import { div as MotionDiv } from "framer-motion/m";
import { AlertTriangle, PanelRight } from "lucide-react";

import { EmptyResultsState } from "@/components/results/EmptyResultsState";
import { ResultCard } from "@/components/results/ResultCard";
import { ResultsSkeleton } from "@/components/results/ResultsSkeleton";
import { Button } from "@/components/ui/button";
import { formatLatency } from "@/lib/format";
import type { SearchResponse } from "@/types/api";

export function ResultsList({
  question,
  response,
  loading,
  latencyMs,
  selectedChunkId,
  hasFilter,
  showInspection,
  onSelectResult,
  onClearFilter,
  onToggleInspection,
}: {
  question: string;
  response: SearchResponse | null;
  loading: boolean;
  latencyMs: number | null;
  selectedChunkId: string | null;
  hasFilter: boolean;
  showInspection: boolean;
  onSelectResult: (chunkId: string) => void;
  onClearFilter: () => void;
  onToggleInspection: () => void;
}) {
  const reducedMotion = useReducedMotion();

  if (loading) {
    return <ResultsSkeleton />;
  }
  if (!response) return null;

  const { results, reranked, rerank_warning: warning } = response;

  return (
    <section aria-label="Search results" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold">Matching passages</h2>
          <p className="mt-0.5 text-[11px] text-muted-foreground tabular">
            {results.length} passage{results.length === 1 ? "" : "s"}
            {reranked === true ? " · re-ranked" : " · cosine baseline"}
            {latencyMs !== null && ` · ${formatLatency(latencyMs)}`}
          </p>
        </div>
        <Button
          type="button"
          variant={showInspection ? "secondary" : "ghost"}
          size="xs"
          aria-pressed={showInspection}
          onClick={onToggleInspection}
          className="gap-1.5 text-xs lg:hidden"
        >
          <PanelRight />
          Inspect
        </Button>
      </div>

      {warning && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning/5 px-3 py-2.5 text-xs text-warning"
        >
          <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span>{warning}</span>
        </div>
      )}

      {results.length === 0 ? (
        <EmptyResultsState hasFilter={hasFilter} onClearFilter={onClearFilter} />
      ) : (
        <LazyMotion features={domAnimation} strict>
          <div className="space-y-2.5">
            {results.map((result, index) => (
              <MotionDiv
                key={result.chunk_id}
                initial={reducedMotion ? false : { opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.16, delay: reducedMotion ? 0 : index * 0.025 }}
              >
                <ResultCard
                  result={result}
                  query={question}
                  selected={result.chunk_id === selectedChunkId}
                  onSelect={() => onSelectResult(result.chunk_id)}
                />
              </MotionDiv>
            ))}
          </div>
        </LazyMotion>
      )}
    </section>
  );
}
