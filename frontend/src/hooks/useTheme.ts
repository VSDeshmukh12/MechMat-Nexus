import { useCallback, useEffect, useState } from "react";
export function useTheme() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));
  const toggle = useCallback(() => { const next = !document.documentElement.classList.contains("dark"); document.documentElement.classList.toggle("dark", next); try { localStorage.setItem("mmn-theme", next ? "dark" : "light"); } catch { /* storage may be blocked */ } setDark(next); }, []);
  useEffect(() => { const o = new MutationObserver(() => setDark(document.documentElement.classList.contains("dark"))); o.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] }); return () => o.disconnect(); }, []);
  return { dark, toggle };
}
/** Resolved chart colours (SVG needs concrete values); refreshes when the theme changes. */
export function useChartColors() {
  const { dark } = useTheme();
  return dark
    ? { ink: "#e2e8f0", muted: "#94a3b8", line: "#334155", dataset: "#60a5fa", estimate: "#fb923c", good: "#4ade80", bad: "#f87171", surface: "#111827", series: ["#338ced", "#00a888", "#9887ef", "#e24d8b", "#d28e05"] }
    : { ink: "#0f172a", muted: "#5f6d82", line: "#dae1eb", dataset: "#1e40af", estimate: "#c2410c", good: "#15803d", bad: "#b91c1c", surface: "#ffffff", series: ["#257de0", "#00b894", "#6a4ce2", "#ee7fac", "#f2a600"] };
}
