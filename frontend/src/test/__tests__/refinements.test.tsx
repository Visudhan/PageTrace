import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ResultCard } from "@/components/results/ResultCard";
import { StatusBanners } from "@/components/results/StatusBanners";
import { ExpandableSourceText } from "@/components/source/ExpandableSourceText";
import { formatPassage } from "@/lib/passage";
import { createInitialState, workspaceReducer } from "@/hooks/useWorkspaceState";
import { baselineResponse, documentA, uploadSuccess } from "@/test/fixtures";
import { jsonResponse, pdfFile, renderApp, setViewport, stubBackend, type StubRoutes } from "@/test/renderApp";

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("passage presentation", () => {
  it("repairs only confirmed list markers and conservative prose wraps", () => {
    const original = "\uf097Transactions form a single \nlogical unit.\n\uf0a1 Second item\n\uf0f7 Nested item\n\uf0e6 Another item";
    expect(formatPassage(original)).toBe("• Transactions form a single logical unit.\n• Second item\n• Nested item\n• Another item");
    expect(original).toContain("\uf097");
  });
  it("preserves Unicode, math, code, indentation, paragraphs and ambiguous glyphs", () => {
    const original = "α → β ≤ ∞, x² ≠ y, ∑(n)\n  code(x) = y;\n\nHeading\nNew paragraph\nx + \ny\nx ≤ y \nplus z\nread(Q)\nwrite(Q)\nλ \uf097 \uf123\nnon-\nbreaking";
    expect(formatPassage(original)).toBe(original);
  });
  it("highlights whole query terms safely and supports expand, collapse and selection", async () => {
    const user = userEvent.setup();
    const select = vi.fn();
    render(<ResultCard result={baselineResponse.results[0]} query="atomicity <script>" selected onSelect={select} />);
    const article = screen.getByRole("article", { name: "Result 1" });
    expect(article.querySelector("mark")).toHaveTextContent("Atomicity");
    expect(article.querySelector("script")).toBeNull();
    expect(within(article).getByText("Selected")).toBeInTheDocument();
    await user.click(within(article).getByRole("button", { name: "Expand" }));
    expect(within(article).getByRole("button", { name: "Collapse" })).toHaveAttribute("aria-expanded", "true");
    await user.click(within(article).getByRole("button", { name: "Collapse" }));
    const inspect = within(article).getByRole("button", { name: /Inspect/ });
    inspect.focus();
    await user.keyboard("{Enter}");
    expect(select).toHaveBeenCalledOnce();
  });
  it("copies original text and exposes the unmodified extraction", async () => {
    const user = userEvent.setup();
    const copy = vi.spyOn(navigator.clipboard, "writeText").mockResolvedValue();
    const original = "\uf097Atomicity forms a single \nlogical unit.";
    render(<ExpandableSourceText text={original} />);
    expect(screen.getByText("• Atomicity forms a single logical unit.")).toBeInTheDocument();
    await user.click(screen.getByLabelText("Show original extracted passage"));
    expect(screen.getByRole("region", { name: "Source passage" }).textContent).toContain(original);
    await user.click(screen.getByRole("button", { name: "Copy Passage" }));
    expect(copy).toHaveBeenCalledWith(original);
    expect(screen.getByRole("status")).toHaveTextContent("Original text copied.");
  });
  it("reports clipboard failures without losing the passage", async () => {
    const user = userEvent.setup();
    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("denied"));
    render(<ExpandableSourceText text="Retain this text" />);
    await user.click(screen.getByRole("button", { name: "Copy Passage" }));
    expect(screen.getByRole("status")).toHaveTextContent("Copy unavailable");
    expect(screen.getByText("Retain this text")).toBeInTheDocument();
  });
});

describe("notifications and homepage", () => {
  it("expires information and success after four seconds, keeping errors and warnings", () => {
    vi.useFakeTimers();
    const dismiss = vi.fn();
    const banners = [
      { id: "info", tone: "info" as const, text: "Already uploaded" },
      { id: "success", tone: "success" as const, text: "Indexed" },
      { id: "error", tone: "error" as const, text: "Search failed" },
      { id: "warning", tone: "warning" as const, text: "Indexing failed" },
    ];
    const { rerender, unmount } = render(<StatusBanners banners={banners} onDismiss={dismiss} />);
    act(() => vi.advanceTimersByTime(3000));
    rerender(<StatusBanners banners={banners} onDismiss={(id) => dismiss(id)} />);
    act(() => vi.advanceTimersByTime(1000));
    expect(dismiss.mock.calls).toEqual([["info"], ["success"]]);
    fireEvent.click(within(screen.getByRole("alert")).getByRole("button", { name: "Dismiss message" }));
    expect(dismiss).toHaveBeenLastCalledWith("error");
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
  it("clears stale banners when starting a new search", () => {
    const state = { ...createInitialState(), banners: [{ id: "old", tone: "info" as const, text: "Old upload" }] };
    expect(workspaceReducer(state, { type: "START_SEARCH", question: "New query" }).banners).toEqual([]);
  });
  it("uploads directly from the homepage drop area", async () => {
    window.localStorage.clear();
    setViewport(375);
    const routes: StubRoutes = { documents: { documents: [] } };
    routes.uploadImpl = async () => {
      routes.documents = { documents: [documentA] };
      return jsonResponse(uploadSuccess);
    };
    const fetch = stubBackend(routes);
    renderApp();
    const welcome = within(screen.getByRole("region", { name: "Welcome" }));
    const drop = welcome.getByRole("button", { name: /Drop a PDF here/ });
    fireEvent.drop(drop, { dataTransfer: { files: [pdfFile()] } });
    expect(await screen.findByText(/Indexed database-notes.pdf/)).toBeInTheDocument();
    expect(fetch.mock.calls.some(([url, init]) => url === "/api/documents" && init?.method === "POST")).toBe(true);
    expect(await screen.findByText("Try a suggested search")).toBeInTheDocument();
    expect(welcome.queryByRole("button", { name: /Drop a PDF here/ })).not.toBeInTheDocument();
  });
});
