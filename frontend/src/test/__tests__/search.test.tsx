import { act, renderHook, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useSearch } from "@/hooks/useSearch";
import {
  baselineResponse,
  documentA,
  rerankFallbackResponse,
  rerankedResponse,
} from "@/test/fixtures";
import {
  jsonResponse,
  renderApp,
  searchBodies,
  setViewport,
  stubBackend,
  type StubRoutes,
} from "@/test/renderApp";

beforeEach(() => {
  window.localStorage.clear();
  setViewport(1440);
  vi.unstubAllGlobals();
});

function renderWithBackend(routes: StubRoutes = {}) {
  const fetchMock = stubBackend({
    documents: { documents: [documentA] },
    ...routes,
  });
  renderApp();
  return fetchMock;
}

async function submitQuestion(question: string) {
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Search question"), `${question}{Enter}`);
  return user;
}

describe("semantic search and re-ranking", () => {
  it("submits on Enter with the exact contract and renders raw distance", async () => {
    const fetchMock = renderWithBackend({ search: baselineResponse });
    await submitQuestion("What is atomicity?");

    expect(await screen.findByRole("article", { name: "Result 1" }))
      .toHaveTextContent("Atomicity means all operations of a transaction complete or none take effect.");
    expect(screen.getByText("Distance 0.3184")).toBeInTheDocument();
    expect(screen.queryByText(/%/)).not.toBeInTheDocument();

    expect(searchBodies(fetchMock)[0]).toEqual({
      question: "What is atomicity?",
      k: 3,
      document_ids: null,
      rerank: false,
    });
  });

  it("sends k and rerank settings when toggled", async () => {
    const fetchMock = renderWithBackend({ search: rerankedResponse });
    const user = userEvent.setup();
    await user.click(await screen.findByRole("switch", { name: /Re-rank results with cross-encoder/i }));
    await user.click(screen.getByRole("combobox", { name: "Results" }));
    await user.click(await screen.findByRole("option", { name: "5" }));

    await user.type(screen.getByLabelText("Search question"), "Quorum writes?{Enter}");
    await waitFor(() => {
      expect(searchBodies(fetchMock)[0]).toMatchObject({ k: 5, rerank: true });
    });
  });

  it("shows cross-encoder scores and rank movement when re-ranked", async () => {
    renderWithBackend({ search: rerankedResponse });
    await submitQuestion("Quorum commits?");

    expect(await screen.findByText("Re-rank score 6.2143")).toBeInTheDocument();
    expect(screen.getByText("↑1")).toBeInTheDocument();
    expect(screen.getByText(/re-ranked/)).toBeInTheDocument();
  });

  it("hides re-ranking metrics and labels cosine baseline when disabled", async () => {
    renderWithBackend({ search: baselineResponse });
    await submitQuestion("Atomicity?");

    expect(await screen.findByText(/2 passages · cosine baseline/)).toBeInTheDocument();
    expect(screen.queryByText(/^Re-rank score /)).not.toBeInTheDocument();
    expect(screen.queryByText(/candidates/)).not.toBeInTheDocument();
  });

  it("shows a fallback notice while still rendering baseline results", async () => {
    renderWithBackend({ search: rerankFallbackResponse });
    await submitQuestion("Atomicity?");

    expect(
      await screen.findByText(/Re-ranking unavailable: model weights not cached/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Distance 0.3184")).toBeInTheDocument();
  });

  it("displays the 422 long-question message verbatim", async () => {
    const detail =
      "Question is 300 tokens including special tokens, which exceeds the embedding model limit of 256 tokens. Shorten the question.";
    renderWithBackend({ searchStatus: 422, searchDetail: detail });
    const user = await submitQuestion("Very long question");
    expect(await screen.findByText(detail)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Dismiss message" }));
    expect(screen.queryByText(detail)).not.toBeInTheDocument();
  });

  it("shows an empty-results state", async () => {
    renderWithBackend({ search: { results: [] } });
    await submitQuestion("Something not in any PDF?");
    expect(await screen.findByText("No matching passages")).toBeInTheDocument();
  });

  it("handles backend unavailability and allows retrying the health check", async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    renderApp();

    expect(await screen.findByText("Backend offline")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Recheck backend connection" }));
    expect(fetchMock.mock.calls.filter(([url]) => url === "/api/health").length).toBeGreaterThan(1);
  });

  it("cancels an earlier in-flight search when a newer one is submitted", async () => {
    const fetchMock = stubBackend({
      searchImpl: async (body, init) => {
        if (body.question === "First") {
          return new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener("abort", () =>
              reject(new DOMException("Aborted", "AbortError"))
            );
          });
        }
        return jsonResponse(baselineResponse);
      },
    });
    const { result } = renderHook(() => useSearch());

    let first!: Promise<unknown>;
    let second!: Promise<unknown>;
    await act(async () => {
      first = result.current.runSearch({ question: "First", k: 3, rerank: false, document_ids: null });
      second = result.current.runSearch({ question: "Second", k: 3, rerank: false, document_ids: null });
    });
    await act(async () => {
      await Promise.all([first, second]);
    });

    expect(fetchMock.mock.calls.filter(([url]) => url === "/api/search").length).toBe(2);
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
    expect(result.current.response?.results[0].text).toBe(
      baselineResponse.results[0].text
    );
  });
});
