import { formatLatency, formatNumber, rankDelta } from "@/lib/format";
import type { SearchResult, SearchResponse } from "@/types/api";

function Metric({
  label,
  value,
  caption,
  tone,
}: {
  label: string;
  value: string;
  caption?: string;
  tone?: "improved" | "regressed";
}) {
  return (
    <div className="rounded-md border bg-card px-3 py-2.5">
      <div className="text-[11px] text-muted-foreground">{label}</div>
      <div
        className={
          "mt-0.5 text-sm font-semibold tabular " +
          (tone === "improved" ? "text-success" : tone === "regressed" ? "text-warning" : "")
        }
      >
        {value}
      </div>
      {caption && <div className="mt-0.5 text-[10px] text-muted-foreground">{caption}</div>}
    </div>
  );
}

export function RankMetrics({
  result,
  response,
  latencyMs,
}: {
  result: SearchResult;
  response: SearchResponse;
  latencyMs: number | null;
}) {
  const delta = rankDelta(result.original_rank, result.rank);
  const reordered = result.original_rank !== result.rank;

  return (
    <div className="grid grid-cols-2 gap-2">
      <Metric label="Final rank" value={`#${result.rank}`} caption="After ranking" />
      <Metric label="Original rank" value={`#${result.original_rank}`} caption="Cosine order" />
      <Metric
        label="Rank movement"
        value={reordered ? delta.label : "—"}
        caption={reordered ? "Original → final" : "Unchanged"}
        tone={
          !reordered
            ? undefined
            : delta.direction === "improved"
              ? "improved"
              : delta.direction === "regressed"
                ? "regressed"
                : undefined
        }
      />
      <Metric
        label="Cosine distance"
        value={formatNumber(result.distance)}
        caption="Lower = closer"
      />
      {result.rerank_score !== null && <Metric
        label="Cross-encoder score"
        value={formatNumber(result.rerank_score)}
        caption="Raw relevance score"
      />}
      {response.candidate_count !== undefined && <Metric
        label="Candidates"
        value={String(response.candidate_count)}
        caption="Retrieved candidates"
      />}
      {latencyMs !== null && (
        <div className="col-span-2 rounded-md border bg-card px-3 py-2 text-[11px] text-muted-foreground tabular">
          Measured request latency:{" "}
          <span className="font-medium text-foreground">{formatLatency(latencyMs)}</span>
        </div>
      )}
    </div>
  );
}
