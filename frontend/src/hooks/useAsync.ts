import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, isAbort } from "../api/client";

export interface AsyncState<T> { data: T | null; error: ApiError | null; loading: boolean; reload: () => void }
/** Runs an async loader whenever `deps` change; ignores stale/cancelled responses. */
export function useAsync<T>(loader: (signal: AbortSignal) => Promise<T>, deps: unknown[], enabled = true): AsyncState<T> {
  const [state, setState] = useState<{ data: T | null; error: ApiError | null; loading: boolean }>({ data: null, error: null, loading: enabled });
  const [nonce, setNonce] = useState(0); const loaderRef = useRef(loader); loaderRef.current = loader;
  useEffect(() => {
    if (!enabled) { setState({ data: null, error: null, loading: false }); return; }
    const ctl = new AbortController(); setState((s) => ({ ...s, loading: true, error: null }));
    loaderRef.current(ctl.signal).then((data) => { if (!ctl.signal.aborted) setState({ data, error: null, loading: false }); })
      .catch((e) => { if (ctl.signal.aborted || isAbort(e)) return; setState({ data: null, error: e instanceof ApiError ? e : new ApiError("network", String(e?.message ?? e)), loading: false }); });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce, enabled]);
  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { ...state, reload };
}

export function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value); useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]); return v;
}
