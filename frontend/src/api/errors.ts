export type ApiErrorKind =
  | "offline"
  | "timeout"
  | "validation"
  | "http"
  | "invalid_response";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;

  constructor(kind: ApiErrorKind, message: string, status?: number) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
  }
}

export const OFFLINE_MESSAGE =
  "Cannot reach the local backend. Start Uvicorn on http://127.0.0.1:8000 and retry.";

export const TIMEOUT_MESSAGE =
  "The request timed out. Indexing may still be running; try again.";

interface FastApiValidationItem {
  msg?: string;
  loc?: Array<string | number>;
}

function detailText(detail: unknown): string | null {
  if (typeof detail === "string" && detail.trim()) return detail.trim();
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item: FastApiValidationItem) =>
        typeof item?.msg === "string" ? item.msg : null
      )
      .filter((msg): msg is string => Boolean(msg));
    if (messages.length > 0) return messages.join(" ");
  }
  return null;
}

export function toHumanReadableError(status: number, detail?: unknown): string {
  const message = detailText(detail);
  if (status === 413) {
    return message ?? "File exceeds the 10 MB limit. Choose a smaller PDF.";
  }
  if (status === 422) {
    return message ?? "The request could not be processed. Check your input and retry.";
  }
  if (status === 400) {
    return message ?? "The uploaded file could not be read as a text-based PDF.";
  }
  if (status >= 500) {
    return "The backend encountered an error while processing the request. Check the server log and retry.";
  }
  return message ?? `Request failed (HTTP ${status}).`;
}

export function isCancellationError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === "AbortError") ||
    (error instanceof Error && error.name === "AbortError")
  );
}
