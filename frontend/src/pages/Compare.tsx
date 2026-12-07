import { useState } from "react";
import { Link } from "react-router-dom";
import { Legend, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip } from "recharts";
import { useAsync, useDebounced } from "../hooks/useAsync";
import { useChartColors } from "../hooks/useTheme";
import { useHealth } from "../context/HealthContext";
import { useCompare } from "../context/CompareContext";
import { getMaterials, postCompare } from "../api/endpoints";
import { Badge, Callout, Card, DatasetBadge, Disclosures, Empty, ErrorState, Loading, PageHeader } from "../components/ui";
import { fmt, shortFamily } from "../lib/format";

export default function Compare() {
  const { state } = useHealth(); const c = useChartColors(); const cmp = useCompare();
  const [q, setQ] = useState(""); const dq = useDebounced(q, 300);
  const ids = cmp.items.map((i) => i.id);
  const res = useAsync((s) => postCompare(ids, undefined, s), [ids.join("|")], ids.length >= 2 && state !== "offline");
  const found = useAsync((s) => getMaterials({ q: dq, page_size: 8 }, s), [dq], dq.trim().length >= 2 && state !== "offline");
  const d = res.data;
  const radarProps = (d?.table ?? []).filter((t) => t.comparable && t.n_with_value === d!.materials.length);
  const radarData = radarProps.map((t) => ({ prop: t.property.replace("_per_Ro", "/Ro"), ...Object.fromEntries(d!.materials.map((m) => [m.id, t.share_of_max[m.id] ?? 0])) }));
  const skipped = (d?.table ?? []).filter((t) => !radarProps.includes(t));

  return (
    <div>
      <PageHeader title="Material Comparison" subtitle="Compare 2–6 materials side by side. Values are dataset values; a blank means the dataset has no value (never zero)." />
      <Card title={`Selected (${cmp.items.length}/6)`} actions={cmp.items.length > 0 ? <button className="btn btn-sm" onClick={cmp.clear}>Clear all</button> : undefined} className="mb-4">
        <div className="flex flex-wrap gap-2" data-testid="selected">{cmp.items.map((i) => <span key={i.id} className="inline-flex items-center gap-1 rounded-full border border-line bg-surface2 px-3 py-1 text-sm">{i.name}<button aria-label={`Remove ${i.name}`} className="ml-1 text-muted hover:text-bad" onClick={() => cmp.remove(i.id)}>✕</button></span>)}{cmp.items.length === 0 && <span className="text-sm text-muted">Nothing selected yet.</span>}</div>
        <div className="mt-3"><input className="input max-w-md" aria-label="Find material to add" placeholder="Search a material to add (e.g. 6061, 4140)…" value={q} onChange={(e) => setQ(e.target.value)} />
          {dq.trim().length >= 2 && <div className="mt-2 max-w-xl rounded-lg border border-line">{found.loading ? <Loading className="!p-3" /> : found.error ? <ErrorState error={found.error} onRetry={found.reload} /> : found.data?.items.length === 0 ? <p className="p-3 text-sm text-muted">No matches.</p> : <ul>{found.data?.items.map((m) => <li key={m.id} className="flex items-center justify-between gap-2 border-b border-line px-3 py-1.5 text-sm last:border-0"><span>{m.name} <span className="text-xs text-muted">{shortFamily(m.family)}</span></span><button className="btn btn-sm" disabled={cmp.has(m.id) || cmp.full} onClick={() => cmp.add({ id: m.id, name: m.name })}>{cmp.has(m.id) ? "Added" : "Add"}</button></li>)}</ul>}</div>}
          {cmp.full && <p className="mt-1 text-xs text-warn">Maximum of 6 reached.</p>}</div>
      </Card>

      {ids.length < 2 ? <Empty title="Select at least two materials">Search above, or use “+ Compare” in the <Link className="underline" to="/explorer">Explorer</Link> or <Link className="underline" to="/recommend">Recommendation</Link> results.</Empty>
        : res.loading ? <Loading /> : res.error ? <ErrorState error={res.error} onRetry={res.reload} /> : d && (
          <div className="space-y-4">
            {d.notes.length > 0 && <Callout tone="warn" title="Comparison notes"><ul className="list-disc pl-5">{d.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></Callout>}
            <Card title="Property table" subtitle="★ marks the best value among those with data (direction-aware: higher for strength, lower for density).">
              <div className="overflow-x-auto"><table className="w-full" data-testid="compare-table"><thead><tr><th className="th">Property</th>{d.materials.map((m) => <th key={m.id} className="th !whitespace-normal">{m.name}<div className="mt-0.5 font-normal normal-case"><DatasetBadge /></div><div className="font-normal normal-case">{shortFamily(m.family)}</div></th>)}</tr></thead><tbody>
                {d.table.map((t) => <tr key={t.property}><td className="td font-medium">{t.label}<div className="text-xs font-normal text-muted">{t.unit} · {t.direction === "benefit" ? "higher better" : "lower better"}{t.derived ? " · derived" : ""}</div></td>
                  {d.materials.map((m) => { const v = t.values[m.id]; const best = t.best_ids.includes(m.id) && t.n_with_value > 1; return <td key={m.id} className={`td ${best ? "bg-good/10 font-semibold" : ""}`}>{v == null ? <span className="text-muted">no dataset value</span> : <>{best && <span className="text-good">★ </span>}{fmt(v)}<div className="mt-1 h-1 rounded bg-line"><div className="h-1 rounded bg-accent" style={{ width: `${(t.share_of_max[m.id] ?? 0) * 100}%` }} /></div></>}</td>; })}</tr>)}
              </tbody></table></div>
              {d.materials.some((m) => m.data_flags.length) && <div className="mt-2 flex flex-wrap gap-1">{d.materials.flatMap((m) => m.data_flags.map((f) => <Badge key={m.id + f} tone="warn">{m.name}: {f}</Badge>))}</div>}
            </Card>
            <Card title="Profile (share of the highest value in this comparison)" subtitle={`Only properties every selected material has: ${radarProps.map((p) => p.property).join(", ") || "none"}. Each axis is scaled to the largest value in the set (not to any absolute limit). For density, a larger share means heavier, not better.`}>
              {radarProps.length < 3 ? <Empty title="Not enough shared properties for a radar chart">At least three properties must have values for every selected material. See the table above.</Empty> : (
                <div className="h-96" data-testid="chart-radar"><ResponsiveContainer><RadarChart data={radarData} outerRadius="72%"><PolarGrid stroke={c.line} /><PolarAngleAxis dataKey="prop" tick={{ fill: c.ink, fontSize: 12 }} /><PolarRadiusAxis domain={[0, 1]} tick={{ fontSize: 10, fill: c.muted }} tickCount={5} />
                  {d.materials.map((m, i) => <Radar key={m.id} name={m.name} dataKey={m.id} stroke={c.series[i % c.series.length]} fill={c.series[i % c.series.length]} fillOpacity={0.12} strokeWidth={2} dot={{ r: 3 }} />)}
                  <Tooltip formatter={(v: number) => `${(v * 100).toFixed(0)}% of max`} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} /><Legend wrapperStyle={{ fontSize: 12 }} /></RadarChart></ResponsiveContainer></div>)}
              {skipped.length > 0 && <p className="mt-2 text-xs text-muted">Left out of the radar (missing for at least one material, or not comparable): {skipped.map((s) => s.property).join(", ")}.</p>}
            </Card>
            <Disclosures items={d.disclosures} title="Comparison limitations" />
          </div>)}
    </div>
  );
}
