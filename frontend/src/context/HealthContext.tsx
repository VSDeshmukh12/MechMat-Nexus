import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { getHealth } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { Health } from "../api/types";

export type ServiceState = "loading" | "ok" | "degraded" | "unavailable" | "offline";
interface Ctx { health: Health | null; error: ApiError | null; state: ServiceState; refresh: () => void; modelLoaded: (task: string) => boolean; dataReady: boolean }
const HealthCtx = createContext<Ctx | null>(null);
export const POLL_MS = 30000;

export function HealthProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<Health | null>(null); const [error, setError] = useState<ApiError | null>(null); const [loading, setLoading] = useState(true);
  const alive = useRef(true);
  const refresh = useCallback(() => {
    getHealth().then((h) => { if (alive.current) { setHealth(h); setError(null); setLoading(false); } })
      .catch((e) => { if (alive.current) { setHealth(null); setError(e instanceof ApiError ? e : new ApiError("network", String(e))); setLoading(false); } });
  }, []);
  useEffect(() => { alive.current = true; refresh(); const t = setInterval(refresh, POLL_MS); const onFocus = () => refresh(); window.addEventListener("focus", onFocus); return () => { alive.current = false; clearInterval(t); window.removeEventListener("focus", onFocus); }; }, [refresh]);
  const value = useMemo<Ctx>(() => {
    const state: ServiceState = loading && !health && !error ? "loading" : error ? "offline" : (health?.status ?? "offline");
    return { health, error, state, refresh, dataReady: !!health?.dataset.loaded, modelLoaded: (t) => !!health?.models[t]?.loaded };
  }, [health, error, loading, refresh]);
  return <HealthCtx.Provider value={value}>{children}</HealthCtx.Provider>;
}
export function useHealth(): Ctx { const c = useContext(HealthCtx); if (!c) throw new Error("useHealth must be used inside HealthProvider"); return c; }
