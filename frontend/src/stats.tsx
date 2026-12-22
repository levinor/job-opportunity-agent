import { createContext, ReactNode, useContext } from "react";
import { useApi } from "./api";
import { useSync } from "./syncStatus";
import { Stats } from "./types";

interface StatsValue {
  stats: Stats | null;
  refreshStats: () => void;
}

const StatsContext = createContext<StatsValue>({ stats: null, refreshStats: () => undefined });

// Header numbers are shared: any view that changes feedback or stages calls refreshStats().
export function StatsProvider({ children }: { children: ReactNode }) {
  const { version } = useSync();
  const { data, reload } = useApi<Stats>("/api/stats", version);
  return <StatsContext.Provider value={{ stats: data, refreshStats: reload }}>{children}</StatsContext.Provider>;
}

export const useStats = () => useContext(StatsContext);
