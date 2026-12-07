/** Number formatting. Missing values are never shown as 0: callers get null/undefined back as an explicit marker. */
export const NO_VALUE = "no dataset value";
export function fmt(v: number | null | undefined, digits?: number): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  const a = Math.abs(v);
  const d = digits ?? (a >= 1000 ? 0 : a >= 100 ? 1 : a >= 10 ? 1 : a >= 1 ? 2 : 3);
  return v.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: d });
}
export const fmtUnit = (v: number | null | undefined, unit?: string, digits?: number) => (v === null || v === undefined ? "—" : `${fmt(v, digits)}${unit ? " " + unit : ""}`);
export const pct = (v: number | null | undefined, digits = 0) => (v === null || v === undefined || !Number.isFinite(v) ? "—" : `${(v * 100).toFixed(digits)}%`);
export const fixed = (v: number | null | undefined, digits = 3) => (v === null || v === undefined || !Number.isFinite(v) ? "n/a" : v.toFixed(digits));
export const shortFamily = (f: string) => f.replace(" / other non-ferrous", "").replace(" / ferrous", "").replace("Copper-base", "Copper alloy");
export const titleCase = (s: string) => s.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
export function r2Reading(r2: number | null | undefined): { text: string; tone: "good" | "warn" | "bad" } {
  if (r2 === null || r2 === undefined) return { text: "no result", tone: "warn" };
  if (r2 < 0) return { text: "worse than guessing the mean", tone: "bad" };
  if (r2 < 0.3) return { text: "low reliability", tone: "bad" };
  if (r2 < 0.7) return { text: "moderate reliability", tone: "warn" };
  return { text: "good reliability", tone: "good" };
}
