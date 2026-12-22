import { createContext, ReactNode, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api } from "./api";

export interface SyncStatus {
  state: "idle" | "running" | "finished" | "failed";
  done: number;
  total: number;
  new_jobs: number;
  message: string;
}

interface SyncValue {
  status: SyncStatus | null;
  // True once this page has seen the sync running (so an old "finished" is not announced).
  sawRunning: boolean;
  // Bumps whenever the sync stored new jobs; views pass it to useApi to refetch.
  version: number;
  // Manual "Sync now"; a sync that is already running is simply followed.
  syncNow: () => Promise<void>;
  repairLinks: () => Promise<void>;
}

const SyncContext = createContext<SyncValue>({
  status: null,
  sawRunning: false,
  version: 0,
  syncNow: async () => undefined,
  repairLinks: async () => undefined,
});

const FAST_POLL_MS = 2000;
const SLOW_POLL_MS = 8000;

// Polls the Gmail sync status and tells the views when new jobs landed.
export function SyncProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<SyncStatus | null>(null);
  const [sawRunning, setSawRunning] = useState(false);
  const [version, setVersion] = useState(0);
  const previous = useRef<SyncStatus | null>(null);
  const pollNow = useRef<() => void>(() => undefined);

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;

    async function poll() {
      window.clearTimeout(timer);
      let next: SyncStatus | null = null;
      try {
        next = await api<SyncStatus>("/api/sync/status");
      } catch {
        // The API may be restarting; try again on the next tick.
      }
      if (cancelled) return;
      if (next) {
        const before = previous.current;
        if (next.state === "running") setSawRunning(true);
        const gotJobs =
          before !== null &&
          next.state === "running" &&
          next.new_jobs > (before.state === "running" ? before.new_jobs : 0);
        const justFinished = before?.state === "running" && next.state !== "running" && next.new_jobs > 0;
        if (gotJobs || justFinished) setVersion((value) => value + 1);
        previous.current = next;
        setStatus(next);
      }
      timer = window.setTimeout(poll, next?.state === "running" ? FAST_POLL_MS : SLOW_POLL_MS);
    }

    pollNow.current = poll;
    poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, []);

  const syncNow = useCallback(async () => {
    try {
      await api<SyncStatus>("/api/sync/run", { method: "POST" });
    } catch {
      // 409: already running, which is what the user wants to see anyway.
    }
    pollNow.current();
  }, []);

  const repairLinks = useCallback(async () => {
    try {
      await api<SyncStatus>("/api/sync/repair-links", { method: "POST" });
    } catch {
      // 409: an operation is already running; follow its status.
    }
    pollNow.current();
  }, []);

  return <SyncContext.Provider value={{ status, sawRunning, version, syncNow, repairLinks }}>{children}</SyncContext.Provider>;
}

export const useSync = () => useContext(SyncContext);
