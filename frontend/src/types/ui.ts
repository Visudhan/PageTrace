export type ThemePreference = "light" | "dark" | "system";
export type SearchMode = "normal" | "compare";

export type ConnectionState = "checking" | "online" | "offline";

export interface HistoryEntry {
  id: string;
  question: string;
  k: number;
  rerank: boolean;
  documentIds: string[] | null;
  timestamp: string;
  resultCount: number;
  mode?: SearchMode;
}

/** Only non-sensitive preferences are persisted; history is session-only by default. */
export interface Settings {
  theme: ThemePreference;
  persistHistory: boolean;
  defaultK: number;
  defaultRerank: boolean;
  showInspection: boolean;
}

export interface BannerMessage {
  id: string;
  tone: "error" | "warning" | "info" | "success";
  text: string;
}
