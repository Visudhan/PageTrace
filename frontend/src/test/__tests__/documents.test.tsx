import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  documentA,
  documentB,
  uploadDuplicate,
  uploadSuccess,
} from "@/test/fixtures";
import {
  jsonResponse,
  pdfFile,
  renderApp,
  searchBodies,
  setViewport,
  stubBackend,
} from "@/test/renderApp";

beforeEach(() => {
  window.localStorage.clear();
  setViewport(1440);
  vi.unstubAllGlobals();
});

async function openUploadDialog() {
  renderApp();
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Upload document" }));
  return user;
}

describe("document management", () => {
  it("uploads a PDF, shows an indexed banner and refreshes the library", async () => {
    const fetchMock = stubBackend({
      documents: { documents: [documentA] },
      upload: uploadSuccess,
    });
    const user = await openUploadDialog();

    const input = screen.getByRole("dialog").querySelector('input[type="file"]') as HTMLInputElement;
    await user.upload(input, pdfFile());

    expect(
      await screen.findByText(/Indexed database-notes.pdf \(4 pages, 9 chunks\)/i)
    ).toBeInTheDocument();
    expect((await screen.findAllByText(/database-notes.pdf/)).length).toBeGreaterThan(0);
    expect(await screen.findByText("Library (1)")).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([url, init]) => url === "/api/documents" && init?.method === "POST")
    ).toBe(true);
  });

  it("supports drag-and-drop upload", async () => {
    stubBackend({ documents: { documents: [] }, upload: uploadSuccess });
    await openUploadDialog();

    const dropZone = screen.getByRole("button", { name: /Drop a PDF here/i });
    fireEvent.dragOver(dropZone);
    fireEvent.drop(dropZone, { dataTransfer: { files: [pdfFile()] } });

    expect(await screen.findByText(/Indexed database-notes.pdf/i)).toBeInTheDocument();
  });

  it("shows a duplicate notification without inflating the library", async () => {
    stubBackend({
      documents: { documents: [documentA] },
      upload: uploadDuplicate,
    });
    const user = await openUploadDialog();
    const input = screen.getByRole("dialog").querySelector('input[type="file"]') as HTMLInputElement;

    await user.upload(input, pdfFile());
    expect(
      await screen.findByText(/Already in library: database-notes.pdf/i)
    ).toBeInTheDocument();
    expect(await screen.findByText("Library (1)")).toBeInTheDocument();
  });

  it("surfaces indexing failure and marks the document as not indexed", async () => {
    stubBackend({
      documents: { documents: [documentA] },
      upload: { ...uploadSuccess, indexed: false, index_error: "embedding model unavailable" },
    });
    const user = await openUploadDialog();
    const input = screen.getByRole("dialog").querySelector('input[type="file"]') as HTMLInputElement;

    await user.upload(input, pdfFile());
    expect(
      await screen.findByText(/indexing failed: embedding model unavailable/i)
    ).toBeInTheDocument();
    expect(await screen.findByText(/Not indexed:/i)).toBeInTheDocument();
  });

  it("shows human-readable backend upload errors", async () => {
    stubBackend({
      documents: { documents: [] },
      uploadImpl: async () => jsonResponse({ detail: "File too large" }, 413),
    });
    const user = await openUploadDialog();
    const input = screen.getByRole("dialog").querySelector('input[type="file"]') as HTMLInputElement;

    await user.upload(input, pdfFile());
    expect(await screen.findByText("Upload failed")).toBeInTheDocument();
    expect(screen.getByText("File too large")).toBeInTheDocument();
  });

  it("rejects files over 10 MB before calling the backend", async () => {
    const fetchMock = stubBackend({ documents: { documents: [] } });
    const user = await openUploadDialog();
    const input = screen.getByRole("dialog").querySelector('input[type="file"]') as HTMLInputElement;

    await user.upload(input, pdfFile("huge.pdf", 11 * 1024 * 1024));
    expect(
      await screen.findByText(/File exceeds the 10 MB limit/)
    ).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([, init]) => init?.method === "POST")
    ).toBe(false);
  });

  it("shows an empty library state", async () => {
    stubBackend({ documents: { documents: [] } });
    renderApp();
    expect(await screen.findByText("No PDFs yet")).toBeInTheDocument();
    expect(screen.getByText("Upload a PDF to search")).toBeInTheDocument();
  });

  it("filters searches by selected documents and clears the filter", async () => {
    const fetchMock = stubBackend({
      documents: { documents: [documentA, documentB] },
      search: { results: [] },
    });
    const user = userEvent.setup();
    renderApp();

    await user.click(
      await screen.findByRole("checkbox", { name: `Filter search to ${documentA.filename}` })
    );
    await user.type(screen.getByLabelText("Search question"), "How does recovery work?{Enter}");

    await waitFor(() => {
      expect(searchBodies(fetchMock)[0]).toMatchObject({
        document_ids: [documentA.document_id],
      });
    });

    expect(screen.getByText(/Filtered to 1 document/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear filter" }));

    await user.click(screen.getByRole("button", { name: /Search/ }));
    await waitFor(() => {
      const bodies = searchBodies(fetchMock);
      expect(bodies[bodies.length - 1].document_ids).toBeNull();
    });
  });
});
