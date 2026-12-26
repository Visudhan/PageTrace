import { afterEach, describe, expect, it, vi } from "vitest";

import { getHealth, listDocuments, searchDocuments } from "@/api/endpoints";
import { ApiError, OFFLINE_MESSAGE, TIMEOUT_MESSAGE } from "@/api/errors";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("API client", () => {
  it("parses GET /api/health and GET /api/documents", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ status: "ok" }))
      .mockResolvedValueOnce(jsonResponse({ documents: [] }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getHealth()).resolves.toEqual({ status: "ok" });
    await expect(listDocuments()).resolves.toEqual({ documents: [] });
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "/api/health",
      expect.objectContaining({ method: "GET" })
    );
    expect(fetchMock).toHaveBeenNthCalledWith(2, "/api/documents", expect.any(Object));
  });

  it("maps network failures to a clear offline error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(getHealth()).rejects.toEqual(
      expect.objectContaining({ kind: "offline", message: OFFLINE_MESSAGE })
    );
  });

  it("maps 422 detail text verbatim for long questions", async () => {
    const detail =
      "Question is 300 tokens including special tokens, which exceeds the embedding model limit of 256 tokens. Shorten the question.";
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail }, 422)));
    await expect(
      searchDocuments({ question: "too long", k: 3, document_ids: null, rerank: false })
    ).rejects.toEqual(
      expect.objectContaining({ kind: "http", status: 422, message: detail })
    );
  });

  it("maps Pydantic validation arrays to readable text", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: [{ msg: "question must not be empty." }] }, 422)
      )
    );
    await expect(
      searchDocuments({ question: "", k: 3, document_ids: null, rerank: false })
    ).rejects.toThrow("question must not be empty.");
  });

  it("maps 413 and 500 to human-readable messages", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ detail: "File too large" }, 413))
      .mockResolvedValueOnce(jsonResponse({ detail: "internal" }, 500));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getHealth()).rejects.toThrow("File too large");
    await expect(getHealth()).rejects.toThrow("backend encountered an error");
  });

  it("throws a timeout ApiError after the configured timeout", async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener("abort", () =>
              reject(new DOMException("Aborted", "AbortError"))
            );
          })
      )
    );
    const assertion = expect(getHealth()).rejects.toEqual(
      expect.objectContaining({ kind: "timeout", message: TIMEOUT_MESSAGE })
    );
    await vi.advanceTimersByTimeAsync(5_000);
    await assertion;
  });

  it("propagates external cancellation as an AbortError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener("abort", () =>
              reject(new DOMException("Aborted", "AbortError"))
            );
          })
      )
    );
    const controller = new AbortController();
    const pending = listDocuments(controller.signal);
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  });

  it("reports an invalid JSON response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("not json", { status: 200 }))
    );
    await expect(getHealth()).rejects.toBeInstanceOf(ApiError);
    await expect(getHealth()).rejects.toMatchObject({ kind: "invalid_response" });
  });
});
