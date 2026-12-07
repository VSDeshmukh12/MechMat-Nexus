// Central HTTP layer. Every network call in the app goes through request(); components never call fetch directly.
export const API_BASE_URL: string = ((import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
export type ApiErrorKind = "network" | "timeout" | "http" | "parse";
export interface FieldIssue { loc: string[]; msg: string }

export class ApiError extends Error {
  kind: ApiErrorKind; status: number; fields: FieldIssue[]; extra: Record<string, unknown>;
  constructor(kind: ApiErrorKind, message: string, status = 0, fields: FieldIssue[] = [], extra: Record<string, unknown> = {}) {
    super(message); this.name = "ApiError"; this.kind = kind; this.status = status; this.fields = fields; this.extra = extra;
  }
  get isOffline() { return this.kind === "network" || this.kind === "timeout"; }
}

/** Turns FastAPI error bodies ({detail: string} or {detail: [{loc,msg}]}) into a readable message. */
export function describeErrorBody(body: unknown, status: number): { message: string; fields: FieldIssue[]; extra: Record<string, unknown> } {
  const fallback = `The server answered with HTTP ${status}.`;
  if (!body || typeof body !== "object") return { message: fallback, fields: [], extra: {} };
  const b = body as Record<string, unknown>; const { detail, ...extra } = b;
  if (typeof detail === "string") return { message: detail, fields: [], extra };
  if (Array.isArray(detail)) {
    const fields = detail.map((d) => ({ loc: (d?.loc ?? []).map(String), msg: String(d?.msg ?? "invalid value") }));
    const msg = fields.map((f) => `${f.loc.filter((x: string) => x !== "body").join(".") || "request"}: ${f.msg}`).join("; ");
    return { message: msg || fallback, fields, extra };
  }
  return { message: fallback, fields: [], extra };
}

export interface RequestOptions { method?: "GET" | "POST"; query?: Record<string, string | number | boolean | string[] | undefined | null>; body?: unknown; signal?: AbortSignal; timeoutMs?: number; acceptStatuses?: number[] }

export function buildUrl(path: string, query?: RequestOptions["query"]): string {
  const url = new URL(API_BASE_URL + path);
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => url.searchParams.append(k, x)); else url.searchParams.set(k, String(v));
  }
  return url.toString();
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const { method = "GET", query, body, signal, timeoutMs = 30000, acceptStatuses = [] } = opts;
  const ctl = new AbortController(); let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; ctl.abort(); }, timeoutMs);
  const onAbort = () => ctl.abort(); signal?.addEventListener("abort", onAbort);
  try {
    let res: Response;
    try {
      res = await fetch(buildUrl(path, query), { method, signal: ctl.signal, headers: body !== undefined ? { "Content-Type": "application/json", Accept: "application/json" } : { Accept: "application/json" }, body: body !== undefined ? JSON.stringify(body) : undefined });
    } catch (e) {
      if (signal?.aborted) throw e;                                   // caller cancelled: let the hook ignore it
      if (timedOut) throw new ApiError("timeout", `The API did not answer within ${Math.round(timeoutMs / 1000)} s (${API_BASE_URL}).`);
      throw new ApiError("network", `Cannot reach the MMN API at ${API_BASE_URL}. Is the backend running? Start it with .\\run_api.ps1`);
    }
    let data: unknown = null; const text = await res.text();
    if (text) { try { data = JSON.parse(text); } catch { if (res.ok) throw new ApiError("parse", "The API returned a response that is not valid JSON.", res.status); } }
    if (!res.ok && !acceptStatuses.includes(res.status)) { const d = describeErrorBody(data, res.status); throw new ApiError("http", d.message, res.status, d.fields, d.extra); }
    return data as T;
  } finally { clearTimeout(timer); signal?.removeEventListener("abort", onAbort); }
}

export const isAbort = (e: unknown) => e instanceof DOMException && e.name === "AbortError";
