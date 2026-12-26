import { ApiError, isCancellationError, OFFLINE_MESSAGE, TIMEOUT_MESSAGE, toHumanReadableError } from "./errors";

interface RequestOptions {
  method?: "GET" | "POST";
  body?: BodyInit;
  headers?: HeadersInit;
  timeoutMs: number;
  signal?: AbortSignal;
}

const TIMEOUT_REASON = "pagetrace-timeout";

/** Native fetch wrapper with timeouts, cancellation and FastAPI error mapping. */
export async function requestJson<T>(
  path: string,
  options: RequestOptions
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(TIMEOUT_REASON), options.timeoutMs);
  const forwardAbort = () => controller.abort(options.signal?.reason);

  if (options.signal?.aborted) {
    window.clearTimeout(timer);
    throw options.signal.reason ?? new DOMException("Aborted", "AbortError");
  }
  options.signal?.addEventListener("abort", forwardAbort, { once: true });

  try {
    let response: Response;
    try {
      response = await fetch(path, {
        method: options.method ?? "GET",
        body: options.body,
        headers: options.headers,
        signal: controller.signal,
      });
    } catch (error) {
      if (controller.signal.reason === TIMEOUT_REASON) {
        throw new ApiError("timeout", TIMEOUT_MESSAGE);
      }
      if (isCancellationError(error)) throw error;
      throw new ApiError("offline", OFFLINE_MESSAGE);
    }

    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      if (!response.ok) {
        throw new ApiError("http", toHumanReadableError(response.status), response.status);
      }
      throw new ApiError("invalid_response", "The backend returned an unreadable response.");
    }

    if (!response.ok) {
      const detail =
        payload && typeof payload === "object" && "detail" in payload
          ? (payload as { detail: unknown }).detail
          : payload;
      throw new ApiError("http", toHumanReadableError(response.status, detail), response.status);
    }

    return payload as T;
  } finally {
    window.clearTimeout(timer);
    options.signal?.removeEventListener("abort", forwardAbort);
  }
}
