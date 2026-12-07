import type { ReactNode } from "react";
import { ApiError } from "../../api/client";

const ICONS: Record<string, string> = {
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z", search: "M11 19a8 8 0 100-16 8 8 0 000 16zM21 21l-4.3-4.3",
  spark: "M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z", target: "M12 22a10 10 0 100-20 10 10 0 000 20zM12 17a5 5 0 100-10 5 5 0 000 10zM12 13a1 1 0 100-2 1 1 0 000 2z",
  columns: "M4 4h6v16H4zM14 4h6v16h-6z", bulb: "M9 18h6M10 21h4M12 3a6 6 0 00-4 10.5c.7.7 1 1.5 1 2.5h6c0-1 .3-1.8 1-2.5A6 6 0 0012 3z",
  info: "M12 22a10 10 0 100-20 10 10 0 000 20zM12 16v-5M12 8h.01", menu: "M4 6h16M4 12h16M4 18h16", x: "M6 6l12 12M18 6L6 18",
  sun: "M12 17a5 5 0 100-10 5 5 0 000 10zM12 1v3M12 20v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M1 12h3M20 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1", moon: "M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z",
  warn: "M12 3l10 18H2zM12 10v5M12 18h.01", plus: "M12 5v14M5 12h14", check: "M5 13l4 4L19 7",
};
export function Icon({ name, className = "h-5 w-5" }: { name: string; className?: string }) {
  return <svg aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={className}><path d={ICONS[name] ?? ""} /></svg>;
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><div><h1 className="h-page">{title}</h1>{subtitle && <p className="mt-1 max-w-3xl text-sm text-muted">{subtitle}</p>}</div>{actions}</div>;
}
export function Card({ title, subtitle, actions, children, className = "", id }: { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; id?: string }) {
  return <section id={id} className={`card ${className}`}>{(title || actions) && <header className="flex flex-wrap items-start justify-between gap-2 border-b border-line px-4 py-3"><div><h2 className="text-sm font-semibold">{title}</h2>{subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}</div>{actions}</header>}<div className="p-4">{children}</div></section>;
}
type Tone = "neutral" | "good" | "warn" | "bad" | "dataset" | "estimate";
const TONES: Record<Tone, string> = {
  neutral: "bg-surface2 text-muted border-line", good: "bg-good/10 text-good border-good/30", warn: "bg-warn/10 text-warn border-warn/30",
  bad: "bg-bad/10 text-bad border-bad/30", dataset: "bg-dataset/10 text-dataset border-dataset/30", estimate: "bg-estimate/10 text-estimate border-estimate/40 border-dashed",
};
export function Badge({ tone = "neutral", children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return <span title={title} className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium ${TONES[tone]}`}>{children}</span>;
}
/** Dataset = measured/handbook value. Estimate = model output (never a measurement). */
export const DatasetBadge = () => <Badge tone="dataset" title="A value stored in the supplied handbook dataset">Dataset value</Badge>;
export const EstimateBadge = ({ label = "Model estimate" }: { label?: string }) => <Badge tone="estimate" title="Produced by a machine-learning model; not a measurement">{label}</Badge>;

export function Spinner({ className = "h-5 w-5" }: { className?: string }) { return <svg role="status" aria-label="Loading" className={`animate-spin ${className}`} viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity=".25" strokeWidth="3" /><path d="M21 12a9 9 0 00-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" /></svg>; }
export function Loading({ label = "Loading…", className = "" }: { label?: string; className?: string }) { return <div data-testid="loading" className={`flex items-center justify-center gap-2 p-8 text-sm text-muted ${className}`}><Spinner />{label}</div>; }
export function ErrorState({ error, onRetry, title = "Could not load this data" }: { error: ApiError | Error; onRetry?: () => void; title?: string }) {
  const offline = error instanceof ApiError && error.isOffline;
  return <div role="alert" data-testid="error-state" className="rounded-lg border border-bad/40 bg-bad/10 p-4 text-sm"><div className="flex items-start gap-2 font-semibold text-bad"><Icon name="warn" className="mt-0.5 h-4 w-4 shrink-0" />{offline ? "The API is not reachable" : title}</div><p className="mt-1 break-words text-ink">{error.message}</p>
    {error instanceof ApiError && error.fields && error.fields.length > 0 && <ul className="mt-2 list-disc pl-5 text-ink">{error.fields.map((f, i) => <li key={i}><code>{f.loc.filter((x) => x !== "body").join(".")}</code>: {f.msg}</li>)}</ul>}
    {onRetry && <button className="btn btn-sm mt-3" onClick={onRetry}>Retry</button>}</div>;
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) { return <div data-testid="empty-state" className="rounded-lg border border-dashed border-line p-8 text-center"><p className="font-medium">{title}</p>{children && <div className="mt-1 text-sm text-muted">{children}</div>}</div>; }
export function Callout({ tone = "neutral", title, children }: { tone?: Tone; title?: ReactNode; children: ReactNode }) {
  return <div className={`rounded-lg border p-3 text-sm ${TONES[tone]} ${tone === "neutral" ? "" : "text-ink"}`}>{title && <div className="mb-0.5 font-semibold">{title}</div>}<div className={tone === "neutral" ? "text-ink" : ""}>{children}</div></div>;
}
export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: "good" | "warn" | "bad" }) {
  return <div className="card p-4"><div className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</div><div className={`mt-1 text-2xl font-bold ${tone ? `text-${tone}` : ""}`}>{value}</div>{hint && <div className="mt-0.5 text-xs text-muted">{hint}</div>}</div>;
}
export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: ReactNode }) { return <label className="block"><span className="label">{label}</span>{children}{hint && <span className="mt-1 block text-xs text-muted">{hint}</span>}</label>; }
export function Disclosures({ items, title = "Data limitations" }: { items: string[]; title?: string }) {
  if (!items.length) return null;
  return <details className="card p-4 text-sm"><summary className="cursor-pointer font-semibold">{title} ({items.length})</summary><ul className="mt-2 list-disc space-y-1 pl-5 text-muted">{items.map((d, i) => <li key={i}>{d}</li>)}</ul></details>;
}
export function Pagination({ page, totalPages, onPage }: { page: number; totalPages: number; onPage: (p: number) => void }) {
  return <nav aria-label="Pagination" className="flex items-center justify-between gap-2 text-sm"><button className="btn btn-sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>← Previous</button><span data-testid="page-indicator" className="text-muted">Page {page} of {Math.max(totalPages, 1)}</span><button className="btn btn-sm" disabled={page >= totalPages} onClick={() => onPage(page + 1)}>Next →</button></nav>;
}
