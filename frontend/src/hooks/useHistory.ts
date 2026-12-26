import { useCallback, useEffect, useState } from "react";

import { STORAGE_KEYS } from "@/lib/constants";
import { readStorage, removeStorage, writeStorage } from "@/lib/storage";
import type { HistoryEntry } from "@/types/ui";

const MAX_ENTRIES = 50;

function createId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

/** Stores question + filter metadata only; never passage text or filenames. */
export function useHistory(persist: boolean) {
  const [history, setHistory] = useState<HistoryEntry[]>(() =>
    persist ? readStorage<HistoryEntry[]>(STORAGE_KEYS.history, []) : []
  );

  useEffect(() => {
    if (!persist) {
      removeStorage(STORAGE_KEYS.history);
      return;
    }
    writeStorage(STORAGE_KEYS.history, history);
  }, [history, persist]);

  const addEntry = useCallback(
    (entry: Omit<HistoryEntry, "id" | "timestamp">) => {
      const next: HistoryEntry = {
        ...entry,
        id: createId(),
        timestamp: new Date().toISOString(),
      };
      setHistory((current) =>
        [next, ...current.filter((item) => item.question !== entry.question ||
          (item.mode ?? "normal") !== (entry.mode ?? "normal"))].slice(
          0,
          MAX_ENTRIES
        )
      );
    },
    []
  );

  const clearHistory = useCallback(() => {
    setHistory([]);
    removeStorage(STORAGE_KEYS.history);
  }, []);

  return { history, addEntry, clearHistory };
}
