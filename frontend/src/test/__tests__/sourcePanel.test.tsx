import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { baselineResponse, documentA, rerankedResponse } from "@/test/fixtures";
import { renderApp, setViewport, stubBackend, type StubRoutes } from "@/test/renderApp";

beforeEach(() => {
  window.localStorage.clear();
  setViewport(1440);
  vi.unstubAllGlobals();
});
function renderWithBackend(routes: StubRoutes = {}) {
  stubBackend({ documents: { documents: [documentA] }, ...routes });
  renderApp();
}
async function submitQuestion(question: string) {
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Search question"), `${question}{Enter}`);
  return user;
}

describe("source inspection panel", () => {
  it("hides the empty panel, prioritizes text, and can close and reopen a source", async () => {
    renderWithBackend({ search: rerankedResponse });
    expect(screen.queryByRole("complementary", { name: "Source panel" })).not.toBeInTheDocument();
    const user = await submitQuestion("Quorum commits?");
    const select = await screen.findByRole("button", { name: /Inspect systems-spec.pdf, page 1/ });
    await user.click(select);
    const panel = within(screen.getByRole("complementary", { name: "Source panel" }));
    expect(panel.getByText("Page 1 · chunk 2")).toBeInTheDocument();
    expect(panel.getByRole("region", { name: "Source passage" })).toHaveTextContent(baselineResponse.results[1].text);
    expect(panel.queryByText("Cosine distance")).not.toBeInTheDocument();
    await user.click(panel.getByText("Retrieval Details"));
    expect(panel.getByText("Cosine distance")).toBeInTheDocument();
    expect(panel.getByText("Candidates").parentElement).toHaveTextContent("10");
    expect(panel.getByText(/Measured request latency/)).toBeInTheDocument();
    await user.click(panel.getByRole("button", { name: "Close source panel" }));
    expect(screen.queryByRole("complementary", { name: "Source panel" })).not.toBeInTheDocument();
    await user.click(select);
    expect(screen.getByRole("complementary", { name: "Source panel" })).toBeInTheDocument();
  });

  it("shows the lazy original vs final table when inspection is enabled", async () => {
    renderWithBackend({ search: rerankedResponse });
    const user = await submitQuestion("Quorum commits?");
    await user.click(await screen.findByRole("button", { name: /Inspect systems-spec.pdf, page 1/ }));
    await user.click(screen.getAllByRole("button", { name: "Inspect" })[0]);
    expect(await screen.findByText("Retrieval inspection")).toBeInTheDocument();
    expect(screen.getByText("10 candidates")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Orig" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Final" })).toBeInTheDocument();
    expect(screen.getByText(/Neither is a confidence or accuracy percentage/)).toBeInTheDocument();
  });

  it("hides unavailable metrics on cosine-only results", async () => {
    renderWithBackend({ search: baselineResponse });
    const user = await submitQuestion("Atomicity?");
    await user.click(await screen.findByRole("button", { name: /Inspect database-notes.pdf, page 2/ }));
    await user.click(screen.getByText("Retrieval Details"));
    expect(screen.getByText("Cosine distance")).toBeInTheDocument();
    expect(screen.queryByText("Cross-encoder score")).not.toBeInTheDocument();
    expect(screen.queryByText("Candidates")).not.toBeInTheDocument();
    expect(screen.queryByText("n/a")).not.toBeInTheDocument();
  });

  it.each([375, 768])("uses a source dialog at %ipx", async (width) => {
    setViewport(width);
    renderWithBackend({ search: baselineResponse });
    const user = await submitQuestion("Atomicity?");
    await user.click(await screen.findByRole("button", { name: /Inspect database-notes.pdf, page 2/ }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Page 2 · chunk 1")).toBeInTheDocument();
    expect(screen.queryByRole("complementary", { name: "Source panel" })).not.toBeInTheDocument();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("provides a mobile navigation drawer", async () => {
    setViewport(375);
    renderWithBackend();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Open navigation" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Upload document" })).toBeInTheDocument();
    expect(within(dialog).getByText(documentA.filename)).toBeInTheDocument();
  });
});
