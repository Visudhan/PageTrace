import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ComparisonWorkspace } from "@/components/comparison/ComparisonWorkspace";
import { compareRankings } from "@/lib/comparison";
import { baselineResponse, documentA } from "@/test/fixtures";
import { renderApp, searchBodies, setViewport, stubBackend } from "@/test/renderApp";
import type { SearchResponse } from "@/types/api";

const complete: SearchResponse = {
  results: Array.from({ length: 10 }, (_, index) => {
    const rank = index + 1;
    const original_rank = rank === 1 ? 10 : rank === 10 ? 1 : rank;
    return { ...baselineResponse.results[0], chunk_id: `candidate-${original_rank}`,
      text: `Passage ${original_rank} about atomicity.`, page: original_rank,
      original_rank, rank, distance: original_rank / 20, rerank_score: 12 - rank };
  }),
  candidate_count: 10, reranked: true, rerank_warning: null,
};

beforeEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.clear();
  setViewport(1366);
});

describe("same-pool comparison integrity", () => {
  it("reconstructs both complete permutations without mutating the response", () => {
    const originalJson = JSON.stringify(complete);
    const view = compareRankings(complete);
    expect(view.original.map(r => r.original_rank)).toEqual([1,2,3,4,5,6,7,8,9,10]);
    expect(view.final.map(r => r.rank)).toEqual([1,2,3,4,5,6,7,8,9,10]);
    expect(view.final[0].chunk_id).toBe("candidate-10");
    expect(new Set(view.original.map(r => r.chunk_id))).toEqual(new Set(view.final.map(r => r.chunk_id)));
    expect(view.counts).toEqual({ evaluated: 10, promoted: 1, demoted: 1, unchanged: 8 });
    expect(JSON.stringify(complete)).toBe(originalJson);
  });

  it.each([
    { ...complete, results: complete.results.slice(0, 3) },
    { ...complete, reranked: false },
    { ...complete, rerank_warning: "Model unavailable" },
    { ...complete, results: complete.results.map(r => ({ ...r, rerank_score: null })) },
    { ...complete, results: complete.results.map(r => ({ ...r, original_rank: 1 })) },
    { ...complete, results: complete.results.map(r => ({ ...r, chunk_id: "duplicate" })) },
    { ...complete, candidate_count: undefined },
  ])("rejects incomplete, fallback or inconsistent comparison %#", (response) => {
    const view = compareRankings(response);
    expect(view.successful).toBe(false);
    expect(view.final).toEqual([]);
    expect(view.counts).toBeNull();
  });

  it("accepts fewer candidates when the filtered pool is complete", () => {
    const response: SearchResponse = { candidate_count: 1, reranked: true,
      results: [{ ...complete.results[1], original_rank: 1, rank: 1 }] };
    expect(compareRankings(response).counts).toEqual({ evaluated: 1, promoted: 0, demoted: 0, unchanged: 1 });
  });
});

describe("comparison workspace", () => {
  it("uses exactly one re-ranking request with full-pool k and document filters", async () => {
    const fetch = stubBackend({ documents: { documents: [documentA] }, search: complete });
    const user = userEvent.setup();
    renderApp();
    await user.click(screen.getByRole("radio", { name: "Compare Retrieval" }));
    expect(screen.queryByRole("switch", { name: /Re-rank results/ })).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Candidates" })).toHaveTextContent("10");
    await user.click(await screen.findByRole("checkbox", { name: /Filter search to/ }));
    await user.type(screen.getByLabelText("Search question"), "Atomicity?{Enter}");
    await screen.findByRole("region", { name: "Retrieval comparison" });
    expect(searchBodies(fetch)).toEqual([{ question: "Atomicity?", k: 10, document_ids: [documentA.document_id], rerank: true }]);
    const left = screen.getByRole("region", { name: "Original semantic ranking" });
    const right = screen.getByRole("region", { name: "Cross-encoder re-ranked" });
    expect(within(left).getAllByRole("article")[0]).toHaveAttribute("data-chunk-id", "candidate-1");
    expect(within(right).getAllByRole("article")[0]).toHaveAttribute("data-chunk-id", "candidate-10");
    expect(within(left).getAllByRole("article")).toHaveLength(10);
    expect(within(right).getAllByRole("article")).toHaveLength(10);
    expect(screen.getByText("Promoted passages").parentElement).toHaveTextContent("1");
    expect(screen.getByText("Demoted passages").parentElement).toHaveTextContent("1");
    expect(screen.getByText("Unchanged passages").parentElement).toHaveTextContent("8");
    expect(screen.getByText("Request latency").parentElement).not.toHaveTextContent("Not measured");
  });

  it("links hover, keyboard focus and persistent selection across columns", async () => {
    const user = userEvent.setup();
    const select = vi.fn();
    render(<ComparisonWorkspace response={complete} question="atomicity" latencyMs={123.45} onSelectResult={select} />);
    const pair = Array.from(document.querySelectorAll('article[data-chunk-id="candidate-10"]'));
    await user.hover(pair[0]);
    pair.forEach(card => expect(card).toHaveAttribute("data-matched", "true"));
    await user.unhover(pair[0]);
    pair.forEach(card => expect(card).toHaveAttribute("data-matched", "false"));
    const expand = within(pair[0] as HTMLElement).getByRole("button", { name: "Expand" });
    act(() => expand.focus());
    pair.forEach(card => expect(card).toHaveAttribute("data-matched", "true"));
    await user.keyboard("{Enter}");
    act(() => expand.blur());
    pair.forEach(card => expect(card).toHaveAttribute("data-matched", "true"));
    expect(select).not.toHaveBeenCalled();
    await user.click(within(pair[0] as HTMLElement).getByRole("button", { name: /Inspect/ }));
    expect(select).toHaveBeenCalledWith("candidate-10");
  });

  it.each([375, 768])("provides arrow-key accessible mobile tabs at %ipx", async (width) => {
    setViewport(width);
    const user = userEvent.setup();
    render(<ComparisonWorkspace response={complete} question="" latencyMs={25} onSelectResult={vi.fn()} />);
    const original = screen.getByRole("tab", { name: "Semantic ranking" });
    const final = screen.getByRole("tab", { name: "Re-ranked results" });
    expect(screen.getAllByRole("tabpanel")).toHaveLength(1);
    expect(original).toHaveAttribute("aria-selected", "true");
    act(() => original.focus());
    await user.keyboard("{ArrowRight}");
    expect(final).toHaveFocus();
    expect(final).toHaveAttribute("aria-selected", "true");
    expect(within(screen.getByRole("tabpanel")).getAllByRole("article")[0]).toHaveAttribute("data-chunk-id", "candidate-10");
    await user.keyboard("{Home}");
    expect(original).toHaveFocus();
    expect(original).toHaveAttribute("aria-selected", "true");
  });

  it("shows fallback only as semantic results without success counts or final ranks", () => {
    const response = { ...complete, reranked: false, rerank_warning: "Model weights unavailable" };
    render(<ComparisonWorkspace response={response} question="" latencyMs={150} onSelectResult={vi.fn()} />);
    expect(screen.getByRole("status", { name: "Comparison status" })).toHaveTextContent("Model weights unavailable");
    expect(screen.queryByText("Candidates evaluated")).not.toBeInTheDocument();
    expect(screen.queryByText("Promoted passages")).not.toBeInTheDocument();
    const right = within(screen.getByRole("region", { name: "Cross-encoder re-ranked" }));
    expect(right.queryAllByRole("article")).toHaveLength(0);
    expect(screen.getAllByText("Final rank unavailable")).toHaveLength(10);
    expect(screen.queryByText(/Cross-encoder score/)).not.toBeInTheDocument();
  });

  it("handles no candidates without claiming re-ranking success", () => {
    render(<ComparisonWorkspace response={{ results: [] }} question="" latencyMs={10} onSelectResult={vi.fn()} />);
    expect(screen.getByRole("status")).toHaveTextContent("No candidates to compare");
    expect(screen.queryByText("Candidates evaluated")).not.toBeInTheDocument();
  });

  it("restores normal settings and cancels pending comparison when switching modes", async () => {
    let signal: AbortSignal | null | undefined;
    const fetch = stubBackend({ documents: { documents: [documentA] },
      searchImpl: async (_body, init) => {
        signal = init?.signal;
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError"))));
      } });
    const user = userEvent.setup();
    renderApp();
    await user.click(screen.getByRole("radio", { name: "Compare Retrieval" }));
    await user.type(screen.getByLabelText("Search question"), "Atomicity?{Enter}");
    await waitFor(() => expect(searchBodies(fetch)).toHaveLength(1));
    await user.click(screen.getByRole("radio", { name: "Normal Search" }));
    expect(signal?.aborted).toBe(true);
    expect(screen.getByRole("combobox", { name: "Results" })).toHaveTextContent("3");
    expect(screen.getByRole("switch", { name: /Re-rank results/ })).not.toBeChecked();
    expect(screen.queryByRole("region", { name: "Retrieval comparison" })).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("allows 20 candidates and reopens comparison history in the correct mode", async () => {
    const fetch = stubBackend({ documents: { documents: [documentA] }, search: complete });
    const user = userEvent.setup();
    renderApp();
    await user.click(screen.getByRole("radio", { name: "Compare Retrieval" }));
    await user.click(screen.getByRole("combobox", { name: "Candidates" }));
    await user.click(screen.getByRole("option", { name: "20" }));
    await user.type(screen.getByLabelText("Search question"), "Atomicity?{Enter}");
    await screen.findByText("Candidates evaluated");
    await user.click(screen.getByRole("radio", { name: "Normal Search" }));
    await user.click(screen.getByRole("button", { name: /Atomicity\?.*comparison/ }));
    await waitFor(() => expect(searchBodies(fetch)).toHaveLength(2));
    expect(searchBodies(fetch).every(body => body.k === 20 && body.rerank === true)).toBe(true);
    expect(screen.getByRole("radio", { name: "Compare Retrieval" })).toBeChecked();
  });
});
