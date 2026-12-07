import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { COMPARE_MAX } from "../lib/constants";
export interface Picked { id: string; name: string }
interface Ctx { items: Picked[]; add: (p: Picked) => boolean; remove: (id: string) => void; clear: () => void; has: (id: string) => boolean; full: boolean }
const KEY = "mmn-compare"; const CompareCtx = createContext<Ctx | null>(null);
const load = (): Picked[] => { try { const v = JSON.parse(localStorage.getItem(KEY) ?? "[]"); return Array.isArray(v) ? v.filter((x) => x?.id && x?.name).slice(0, COMPARE_MAX) : []; } catch { return []; } };
export function CompareProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Picked[]>(load);
  const save = (n: Picked[]) => { setItems(n); try { localStorage.setItem(KEY, JSON.stringify(n)); } catch { /* ignore */ } };
  const add = useCallback((p: Picked) => { if (items.some((i) => i.id === p.id) || items.length >= COMPARE_MAX) return false; save([...items, p]); return true; }, [items]);
  const remove = useCallback((id: string) => save(items.filter((i) => i.id !== id)), [items]);
  const clear = useCallback(() => save([]), []);
  const value = useMemo(() => ({ items, add, remove, clear, has: (id: string) => items.some((i) => i.id === id), full: items.length >= COMPARE_MAX }), [items, add, remove, clear]);
  return <CompareCtx.Provider value={value}>{children}</CompareCtx.Provider>;
}
export function useCompare(): Ctx { const c = useContext(CompareCtx); if (!c) throw new Error("useCompare must be used inside CompareProvider"); return c; }
