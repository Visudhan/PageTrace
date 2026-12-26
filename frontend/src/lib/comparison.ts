import type { SearchResponse } from "@/types/api";

/** Reconstruct two views of one response; never retrieve or rescore here. */
export function compareRankings(response: SearchResponse) {
  const original = [...response.results].sort((a, b) => a.original_rank - b.original_rank);
  const final = [...response.results].sort((a, b) => a.rank - b.rank);
  const n = original.length;
  const complete = response.candidate_count === n &&
    new Set(original.map((item) => item.chunk_id)).size === n &&
    original.every((item, index) => item.original_rank === index + 1) &&
    final.every((item, index) => item.rank === index + 1) &&
    final.every((item) => item.rerank_score !== null && Number.isFinite(item.rerank_score));
  const successful = n > 0 && response.reranked === true && !response.rerank_warning && complete;
  const reason = response.rerank_warning ||
    (response.reranked !== true
      ? "The cross-encoder did not complete re-ranking. Only semantic results are available."
      : "The response does not contain a complete, scored candidate set. A valid comparison cannot be shown.");
  return {
    original,
    final: successful ? final : [],
    successful,
    reason,
    counts: successful ? {
      evaluated: n,
      promoted: original.filter((item) => item.rank < item.original_rank).length,
      demoted: original.filter((item) => item.rank > item.original_rank).length,
      unchanged: original.filter((item) => item.rank === item.original_rank).length,
    } : null,
  };
}
