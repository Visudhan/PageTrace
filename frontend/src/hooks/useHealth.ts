import { useCallback, useEffect, useState } from "react";

import { getHealth } from "@/api/endpoints";
import { isCancellationError } from "@/api/errors";
import type { ConnectionState } from "@/types/ui";

export function useHealth() {
  const [connection, setConnection] = useState<ConnectionState>("checking");
  const [lastChecked, setLastChecked] = useState<number | null>(null);

  const checkHealth = useCallback(async (signal?: AbortSignal) => {
    setConnection("checking");
    try {
      const result = await getHealth(signal);
      setConnection(result.status === "ok" ? "online" : "offline");
      setLastChecked(Date.now());
    } catch (error) {
      if (isCancellationError(error)) return;
      setConnection("offline");
      setLastChecked(Date.now());
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);
    return () => controller.abort();
  }, [checkHealth]);

  return { connection, lastChecked, checkHealth };
}
