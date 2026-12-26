import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { baselineResponse, documentA, documentB } from "@/test/fixtures";
import { STORAGE_KEYS } from "@/lib/constants";
import {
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
    documents: { documents: [documentA, documentB] },
    search: baselineResponse,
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

describe("history and preferences", () => {
  it("adds session-only history and reopens an entry with its original filters", async () => {
    const fetchMock = renderWithBackend();
    expect(screen.getByText("No searches yet.")).toBeInTheDocument();

    const user = await submitQuestion("What is atomicity?");
    expect(await screen.findByRole("button", { name: /What is atomicity\?/ })).toBeInTheDocument();
    expect(window.localStorage.getItem(STORAGE_KEYS.history)).toBeNull();

    await user.click(
      screen.getByRole("checkbox", { name: `Filter search to ${documentA.filename}` })
    );
    await user.clear(screen.getByLabelText("Search question"));
    await user.type(screen.getByLabelText("Search question"), "Quorum writes?{Enter}");
    await waitFor(() => {
      const bodies = searchBodies(fetchMock);
      expect(bodies.length).toBeGreaterThanOrEqual(2);
      expect(bodies[bodies.length - 1].document_ids).toEqual([documentA.document_id]);
    });

    await user.click(screen.getByRole("button", { name: /Clear filter/i }));
    await user.click(screen.getByRole("button", { name: /What is atomicity\?/ }));

    await waitFor(() => {
      const bodies = searchBodies(fetchMock);
      expect(bodies[bodies.length - 1].question).toBe("What is atomicity?");
      expect(bodies[bodies.length - 1].document_ids).toBeNull();
    });

    await user.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.getByText("No searches yet.")).toBeInTheDocument();
  });

  it("optionally persists only questions and filter metadata", async () => {
    renderWithBackend();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Settings" }));
    await user.click(screen.getByRole("switch", { name: "Persistent search history" }));
    await user.click(screen.getByRole("button", { name: "Close" }));

    await user.type(await screen.findByLabelText("Search question"), "What is atomicity?{Enter}");
    expect(await screen.findByText(/2 passages · cosine baseline/)).toBeInTheDocument();

    const raw = window.localStorage.getItem(STORAGE_KEYS.history);
    expect(raw).not.toBeNull();
    const entries = JSON.parse(raw!) as Array<Record<string, unknown>>;
    expect(entries).toHaveLength(1);
    expect(Object.keys(entries[0]).sort()).toEqual([
      "documentIds",
      "id",
      "k",
      "question",
      "rerank",
      "resultCount",
      "timestamp",
    ]);
    expect(entries[0].question).toBe("What is atomicity?");
    expect(JSON.stringify(entries)).not.toContain("Atomicity means");
    expect(JSON.stringify(entries)).not.toContain(documentA.filename);
  });

  it("switches between dark and light mode from the top bar", async () => {
    renderWithBackend();
    const user = userEvent.setup();

    expect(document.documentElement.classList.contains("dark")).toBe(false);
    await user.click(await screen.findByRole("button", { name: "Switch to dark mode" }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem(STORAGE_KEYS.theme)).toBe("dark");

    await user.click(screen.getByRole("button", { name: "Switch to light mode" }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem(STORAGE_KEYS.theme)).toBe("light");
  });

  it("focuses the question input with the / keyboard shortcut", async () => {
    renderWithBackend();
    const user = userEvent.setup();
    const input = await screen.findByLabelText("Search question");
    expect(input).toHaveFocus();

    await user.click(screen.getByText("Search workspace"));
    expect(input).not.toHaveFocus();
    await user.keyboard("/");
    expect(input).toHaveFocus();
  });
});
