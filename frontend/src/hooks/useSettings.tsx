import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { DEFAULT_TOP_K, STORAGE_KEYS } from "@/lib/constants";
import { readStorage, writeStorage } from "@/lib/storage";
import type { Settings } from "@/types/ui";

type StoredSettings = Omit<Settings, "theme">;

const DEFAULT_SETTINGS: StoredSettings = {
  persistHistory: false,
  defaultK: DEFAULT_TOP_K,
  defaultRerank: false,
  showInspection: false,
};

interface SettingsContextValue {
  settings: StoredSettings;
  updateSettings: (patch: Partial<StoredSettings>) => void;
  resetSettings: () => void;
}

const SettingsContext = createContext<SettingsContextValue | null>(null);

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<StoredSettings>(() => ({
    ...DEFAULT_SETTINGS,
    ...readStorage<Partial<StoredSettings>>(STORAGE_KEYS.settings, {}),
  }));

  useEffect(() => {
    writeStorage(STORAGE_KEYS.settings, settings);
  }, [settings]);

  const updateSettings = useCallback((patch: Partial<StoredSettings>) => {
    setSettings((current) => ({ ...current, ...patch }));
  }, []);

  const resetSettings = useCallback(() => setSettings(DEFAULT_SETTINGS), []);

  const value = useMemo(
    () => ({ settings, updateSettings, resetSettings }),
    [settings, updateSettings, resetSettings]
  );

  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useSettings(): SettingsContextValue {
  const context = useContext(SettingsContext);
  if (!context) throw new Error("useSettings must be used within SettingsProvider");
  return context;
}
