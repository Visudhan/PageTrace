import { formatNumber, rankDelta } from "@/lib/format";
import type { SearchResult } from "@/types/api";

export function OriginalVsFinalTable({ results }: { results: SearchResult[] }) {
  const hasScores = results.some((result) => result.rerank_score !== null);
  return (
    <div className="overflow-x-auto rounded-md border">
      <table className="w-full text-left text-[11px] tabular">
        <thead className="border-b bg-muted/60 text-muted-foreground">
          <tr>
            <th scope="col" className="px-2.5 py-2 font-medium">Orig</th>
            <th scope="col" className="px-2.5 py-2 font-medium">Final</th>
            <th scope="col" className="px-2.5 py-2 font-medium">Δ</th>
            <th scope="col" className="px-2.5 py-2 font-medium">Source</th>
            <th scope="col" className="px-2.5 py-2 font-medium">Distance</th>
            {hasScores && <th scope="col" className="px-2.5 py-2 font-medium">Score</th>}
          </tr>
        </thead>
        <tbody className="divide-y">
          {results.map((result) => {
            const delta = rankDelta(result.original_rank, result.rank);
            return (
              <tr key={result.chunk_id}>
                <td className="px-2.5 py-2">#{result.original_rank}</td>
                <td className="px-2.5 py-2 font-medium">#{result.rank}</td>
                <td
                  className={
                    "px-2.5 py-2 " +
                    (delta.direction === "improved"
                      ? "text-success"
                      : delta.direction === "regressed"
                        ? "text-warning"
                        : "text-muted-foreground")
                  }
                >
                  {delta.label}
                </td>
                <td className="max-w-36 truncate px-2.5 py-2" title={`${result.filename} p. ${result.page}`}>
                  {result.filename} · p. {result.page}
                </td>
                <td className="px-2.5 py-2">{formatNumber(result.distance)}</td>
                {hasScores && <td className="px-2.5 py-2">
                  {result.rerank_score === null ? "—" : formatNumber(result.rerank_score)}
                </td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
