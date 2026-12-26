export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024; // matches backend MAX_UPLOAD_BYTES
export const MIN_TOP_K = 1;
export const MAX_TOP_K = 20;
export const DEFAULT_TOP_K = 3;
// backend.config.RERANK_CANDIDATE_COUNT: request the whole pool, not a top-k subset.
// Comparison also validates candidate_count/rank coverage before claiming success.
export const MIN_COMPARE_CANDIDATES = 10;

export const TIMEOUTS = {
  health: 5_000,
  documents: 10_000,
  upload: 120_000,
  search: 60_000,
} as const;

export const STORAGE_KEYS = {
  theme: "pagetrace.theme",
  settings: "pagetrace.settings.v1",
  history: "pagetrace.history.v1",
} as const;

/** Generic UI examples; these are not evaluation labels or held-out questions. */
export const EXAMPLE_QUESTIONS = [
  "What happens when a transaction fails before commit?",
  "How are leaf pages scanned during a B+ tree lookup?",
  "What does quorum agreement require for a write to succeed?",
  "How does a database recover from a crash using a log?",
] as const;
