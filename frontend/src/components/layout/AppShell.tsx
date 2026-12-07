import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { NAV } from "../../lib/constants";
import { useHealth } from "../../context/HealthContext";
import { useCompare } from "../../context/CompareContext";
import { useTheme } from "../../hooks/useTheme";
import { Icon, Badge } from "../ui";
import { StatusBanner } from "./StatusBanner";

function StatusPill() {
  const { state } = useHealth();
  const map = { loading: ["neutral", "Checking API…"], ok: ["good", "API healthy"], degraded: ["warn", "API degraded"], unavailable: ["bad", "Data unavailable"], offline: ["bad", "API offline"] } as const;
  const [tone, text] = map[state];
  return <span data-testid="status-pill" data-state={state}><Badge tone={tone}>● {text}</Badge></span>;
}

export function AppShell() {
  const [open, setOpen] = useState(false); const { dark, toggle } = useTheme(); const { items } = useCompare(); useLocation();
  const nav = (
    <nav className="flex flex-col gap-1 p-3" aria-label="Main">
      {NAV.map((n) => (
        <NavLink key={n.to} to={n.to} end={n.to === "/"} onClick={() => setOpen(false)}
          className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${isActive ? "bg-white/10 text-white" : "text-nav-ink hover:bg-white/5"}`}>
          <Icon name={n.icon} className="h-4 w-4" />{n.label}{n.to === "/compare" && items.length > 0 && <span className="ml-auto rounded-full bg-white/15 px-2 text-xs">{items.length}</span>}
        </NavLink>
      ))}
    </nav>
  );
  return (
    <div className="flex min-h-full">
      <aside className="hidden w-60 shrink-0 bg-nav lg:block"><div className="px-5 py-5 text-white"><div className="text-lg font-bold tracking-tight">MechMat Nexus</div><div className="text-xs text-nav-ink">Material intelligence platform</div></div>{nav}</aside>
      {open && <div className="fixed inset-0 z-40 lg:hidden"><div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} /><aside className="absolute inset-y-0 left-0 w-64 bg-nav"><div className="flex items-center justify-between px-5 py-5 text-white"><span className="font-bold">MechMat Nexus</span><button aria-label="Close menu" onClick={() => setOpen(false)}><Icon name="x" /></button></div>{nav}</aside></div>}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-surface px-4 py-2.5">
          <button className="btn btn-sm lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}><Icon name="menu" className="h-4 w-4" /></button>
          <div className="flex-1 text-sm font-semibold lg:hidden">MechMat Nexus</div><div className="hidden flex-1 lg:block" />
          <StatusPill />
          <button className="btn btn-sm" onClick={toggle} aria-label="Toggle dark mode"><Icon name={dark ? "sun" : "moon"} className="h-4 w-4" /></button>
        </header>
        <StatusBanner />
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6"><Outlet /></main>
        <footer className="border-t border-line px-4 py-3 text-center text-xs text-muted">MMN — values come from the supplied handbook dataset; model outputs are estimates, not measurements.</footer>
      </div>
    </div>
  );
}
