import { render } from "@testing-library/react";
import { vi } from "vitest";

import App from "@/App";
import type {
  DocumentListResponse,
  SearchResponse,
  UploadDocumentResponse,
} from "@/types/api";

export interface StubRoutes {
  health?: unknown;
  healthStatus?: number;
  documents?: DocumentListResponse;
  documentsStatus?: number;
  upload?: UploadDocumentResponse;
  uploadImpl?: () => Promise<Response>;
  searchImpl?: (body: Record<string, unknown>, init?: RequestInit) => Promise<Response>;
  search?: SearchResponse | ((body: Record<string, unknown>) => SearchResponse);
  searchStatus?: number;
  searchDetail?: unknown;
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function stubBackend(routes: StubRoutes = {}) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = init?.method ?? "GET";

    if (url.startsWith("/api/health")) {
      return jsonResponse(
        routes.health ?? { status: "ok" },
        routes.healthStatus ?? 200
      );
    }
    if (url === "/api/documents" && method === "GET") {
      return jsonResponse(
        routes.documents ?? { documents: [] },
        routes.documentsStatus ?? 200
      );
    }
    if (url === "/api/documents" && method === "POST") {
      if (routes.uploadImpl) return routes.uploadImpl();
      return jsonResponse(routes.upload ?? {});
    }
    if (url === "/api/search" && method === "POST") {
      if (routes.searchImpl) {
        return routes.searchImpl(JSON.parse(String(init?.body ?? "{}")), init);
      }
      if (routes.searchStatus && routes.searchStatus !== 200) {
        return jsonResponse(
          { detail: routes.searchDetail ?? "Search failed" },
          routes.searchStatus
        );
      }
      const body = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
      const result =
        typeof routes.search === "function" ? routes.search(body) : routes.search;
      return jsonResponse(result ?? { results: [] });
    }
    return jsonResponse({ detail: "Not found" }, 404);
  });

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function searchBodies(
  fetchMock: ReturnType<typeof stubBackend>
): Array<Record<string, unknown>> {
  return fetchMock.mock.calls
    .filter(([url, init]) => String(url) === "/api/search" && init?.method === "POST")
    .map(([, init]) =>
      JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>
    );
}

export function setViewport(width: number) {
  window.matchMedia = ((query: string) => {
    const minWidth = /min-width:\s*(\d+)px/.exec(query);
    return {
      matches: minWidth ? width >= Number(minWidth[1]) : false,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    } as MediaQueryList;
  }) as typeof window.matchMedia;
}

export function renderApp() {
  return render(<App />);
}

export function pdfFile(name = "notes.pdf", size = 1024): File {
  return new File([new Uint8Array(size)], name, { type: "application/pdf" });
}
