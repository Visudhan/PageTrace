import { afterEach, describe, expect, it, vi } from "vitest";

import { searchDocuments, uploadDocument } from "@/api/endpoints";
import { MAX_UPLOAD_BYTES } from "@/lib/constants";
import { uploadSuccess } from "@/test/fixtures";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function pdfFile(name = "notes.pdf", size = 1024): File {
  return new File([new Uint8Array(size)], name, { type: "application/pdf" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("endpoints", () => {
  it("sends the exact POST /api/search contract", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ results: [] }));
    vi.stubGlobal("fetch", fetchMock);

    await searchDocuments({
      question: "What is atomicity?",
      k: 5,
      document_ids: ["doc-a"],
      rerank: true,
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/search",
      expect.objectContaining({
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: "What is atomicity?",
          k: 5,
          document_ids: ["doc-a"],
          rerank: true,
        }),
      })
    );
  });

  it("discards chunks from the upload response", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ ...uploadSuccess, chunks: [{ text: "secret" }] }));
    vi.stubGlobal("fetch", fetchMock);

    const result = await uploadDocument(pdfFile());
    expect(result).toEqual(uploadSuccess);
    expect("chunks" in result).toBe(false);
    expect(fetchMock.mock.calls[0][1].body).toBeInstanceOf(FormData);
    expect((fetchMock.mock.calls[0][1].body as FormData).get("file")).toBeTruthy();
  });

  it("rejects non-PDFs, empty files and files over 10 MB locally", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    await expect(uploadDocument(new File(["x"], "notes.txt", { type: "text/plain" })))
      .rejects.toMatchObject({ kind: "validation" });
    await expect(uploadDocument(pdfFile("empty.pdf", 0)))
      .rejects.toMatchObject({ kind: "validation" });
    await expect(uploadDocument(pdfFile("big.pdf", MAX_UPLOAD_BYTES + 1)))
      .rejects.toMatchObject({ kind: "validation" });
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
