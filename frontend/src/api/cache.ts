import { isAbort } from "./client";
// Tiny in-memory cache for responses that do not change while the API is running (properties, evaluation metrics, full material list).
const store = new Map<string, Promise<unknown>>();
export function cached<T>(key: string, load: () => Promise<T>): Promise<T> {
  const hit = store.get(key) as Promise<T> | undefined;
  if (hit) {
    // M6 fix: the shared request is bound to the FIRST caller's AbortSignal. If that caller unmounts (React StrictMode does this
    // immediately in development) the shared request is aborted. A later caller must then start its own request instead of
    // inheriting the abort, otherwise its page stays on "loading" forever.
    return hit.catch((e) => { if (isAbort(e)) return cached(key, load); throw e; });
  }
  const p = load().catch((e) => { store.delete(key); throw e; }); store.set(key, p); return p;   // failures are not cached
}
export const clearCache = () => store.clear();
