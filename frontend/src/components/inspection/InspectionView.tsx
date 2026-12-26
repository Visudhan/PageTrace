import { OriginalVsFinalTable } from "@/components/inspection/OriginalVsFinalTable";
import { formatLatency } from "@/lib/format";
import type { SearchResponse } from "@/types/api";

export default function InspectionView({
  response,
  latencyMs,
}: {
  response: SearchResponse;
  latencyMs: number | null;
}) {
  return (
    <section aria-label="Retrieval inspection" className="space-y-2.5 border-t pt-4">
      <div className="flex items-center justify-between">
        <h3 className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
          Retrieval inspection
        </h3>
        <span className="text-[10px] text-muted-foreground tabular">
          {response.reranked === true
            ? "Re-ranked"
            : response.reranked === false
              ? "Cosine baseline"
              : "Cosine top-k"}
        </span>
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-muted-foreground tabular">
        {response.candidate_count !== undefined && (
          <span>{response.candidate_count} candidates</span>
        )}
        {latencyMs !== null && <span>{formatLatency(latencyMs)} request</span>}
      </div>
      <OriginalVsFinalTable results={response.results} />
      <p className="text-[10px] leading-relaxed text-muted-foreground">
        Distance is raw cosine distance (lower = closer). Score is a raw
        cross-encoder value. Neither is a confidence or accuracy percentage.
      </p>
    </section>
  );
}
