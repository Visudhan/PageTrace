export function formatNumber(value: number, decimals = 4): string {
  return value.toFixed(decimals);
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatLatency(ms: number): string {
  return ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${Math.round(ms)} ms`;
}

export function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Raw rank movement, not a confidence or accuracy measure. */
export function rankDelta(originalRank: number, rank: number): {
  label: string;
  direction: "improved" | "regressed" | "unchanged";
} {
  const delta = originalRank - rank;
  if (delta > 0) return { label: `↑${delta}`, direction: "improved" };
  if (delta < 0) return { label: `↓${Math.abs(delta)}`, direction: "regressed" };
  return { label: "—", direction: "unchanged" };
}
