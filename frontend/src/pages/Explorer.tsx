import { Link } from "react-router-dom";
import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { useAsync, useDebounced } from "../hooks/useAsync";
import { useChartColors } from "../hooks/useTheme";
import { useFamilyStyle } from "../lib/families";
import { useHealth } from "../context/HealthContext";
import { useCompare } from "../context/CompareContext";
import { cached } from "../api/cache";
import { getMaterial, getMaterials, getProperties } from "../api/endpoints";
import type { MaterialSummary, PropertyCode } from "../api/types";
import { Badge, Card, DatasetBadge, Disclosures, Empty, ErrorState, Field, Loading, PageHeader, Pagination } from "../components/ui";
import { fmt, shortFamily } from "../lib/format";
import { TABLE_PROPS } from "../lib/constants";

const PAGE_SIZE = 25;
const SORTS: { v: string; l: string }[] = [{ v: "name", l: "Name" }, { v: "Su", l: "Ultimate strength (Su)" }, { v: "Sy", l: "Yield strength (Sy)" }, { v: "Ro", l: "Density (Ro)" }, { v: "A5", l: "Elongation (A5)" }, { v: "Bhn", l: "Brinell (Bhn)" }];

function DetailPanel({ id, onClose }: { id: string; onClose: () => void }) {
  const { data, loading, error, reload } = useAsync((s) => getMaterial(id, s), [id]);
  const cmp = useCompare(); const props = useAsync((s) => cached("properties", () => getProperties(s)), []);
  return (
    <Card className="min-w-0 overflow-hidden" title={data?.name ?? "Material detail"} subtitle={data ? `${data.family} · ${data.n_dataset_records} dataset record(s)` : undefined}
      actions={<div className="flex gap-2">{data && <button className="btn btn-sm" disabled={cmp.has(data.id) || cmp.full} onClick={() => cmp.add({ id: data.id, name: data.name })}>{cmp.has(data.id) ? "In comparison" : "Add to comparison"}</button>}<button className="btn btn-sm" onClick={onClose}>Close</button></div>}>
      <div data-testid="detail-panel">
        {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : data && (<div className="space-y-4 text-sm">
          <div className="flex flex-wrap items-center gap-2"><DatasetBadge />{data.standards.map((s) => <Badge key={s}>{s}</Badge>)}{data.heat_treatment_classes.map((h) => <Badge key={h} tone="neutral">{h}</Badge>)}</div>
          {data.also_listed_as.length > 0 && <p className="text-muted">Also listed as: {data.also_listed_as.join(", ")}</p>}
          <table className="w-full"><thead><tr><th className="th">Property</th><th className="th">Value</th><th className="th">Origin</th></tr></thead><tbody>
            {Object.entries(data.property_info).map(([code, info]) => { const v = data.properties[code as PropertyCode]; return (
              <tr key={code}><td className="td">{info.label}{info.derived && <span className="ml-1 text-xs text-muted">(derived: {code.includes("per") ? "strength ÷ density" : ""})</span>}</td>
                <td className="td font-medium">{v === null || v === undefined ? <span className="font-normal text-muted">no dataset value</span> : `${fmt(v)} ${info.unit}`}</td>
                <td className="td text-xs text-muted">{v === null || v === undefined ? "—" : info.derived ? "Calculated from dataset values" : "Dataset"}</td></tr>); })}
          </tbody></table>
          {data.data_quality_notes.length > 0 && <div><div className="label">Data-quality notes</div><ul className="list-disc space-y-1 pl-5 text-muted">{data.data_quality_notes.map((n, i) => <li key={i}>{n}</li>)}</ul></div>}
          <div><div className="label">Source records ({data.source_records.length})</div><div className="overflow-x-auto"><table className="w-full text-xs"><thead><tr><th className="th">Record</th><th className="th">Standard</th><th className="th">Listing</th><th className="th">Heat treatment</th><th className="th">Flags</th></tr></thead><tbody>
            {data.source_records.map((r) => <tr key={r.record_id}><td className="td">{r.record_id}</td><td className="td">{r.standard}</td><td className="td">{r.listing_name}</td><td className="td">{r.heat_treatment_text ?? r.heat_treatment_class}</td>
              <td className="td space-x-1">{r.sy_is_specification_limit && <Badge tone="warn" title="Yield strength is a specification limit, not a typical value">Sy spec limit</Badge>}{r.shear_modulus_quality !== "ok" && r.shear_modulus_quality !== "valid" && <Badge tone="warn" title={r.shear_modulus_quality}>G suspect</Badge>}</td></tr>)}
          </tbody></table></div></div>
          {props.data && <p className="text-xs text-muted">Strength units are provisional (MPa); whether Su/Sy are minimum or typical values is unknown.</p>}
        </div>)}
      </div>
    </Card>
  );
}

function Ashby({ families }: { families: string[] }) {
  const c = useChartColors(); const style = useFamilyStyle(families);
  const { data, loading, error, reload } = useAsync(async (s) => {
    const first = await getMaterials({ page_size: 200, page: 1 }, s);
    const rest = await Promise.all(Array.from({ length: first.total_pages - 1 }, (_, i) => getMaterials({ page_size: 200, page: i + 2 }, s)));
    return [first, ...rest].flatMap((p) => p.items);
  }, []);
  const groups = useMemo(() => families.map((f) => ({ f, pts: (data ?? []).filter((m) => m.family === f && m.properties.Ro != null && m.properties.Su != null).map((m) => ({ x: m.properties.Ro as number, y: m.properties.Su as number, name: m.name })) })), [data, families]);
  const plotted = groups.reduce((a, g) => a + g.pts.length, 0);
  return (
    <Card title="Strength vs density (all materials)" subtitle={data ? `${plotted} of ${data.length} materials have both values and are plotted; the rest are omitted, not set to zero.` : "Loading all materials…"}>
      {loading ? <Loading label="Loading all materials for the chart…" /> : error ? <ErrorState error={error} onRetry={reload} /> : (
        <div className="h-96" data-testid="chart-ashby"><ResponsiveContainer><ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 8 }}>
          <CartesianGrid /><XAxis type="number" dataKey="x" name="Density" domain={["auto", "auto"]} tick={{ fontSize: 12 }} label={{ value: "Density (kg/m³)", position: "bottom", offset: 6, fill: c.muted, fontSize: 12 }} />
          <YAxis type="number" dataKey="y" name="Su" scale="log" domain={["auto", "auto"]} tick={{ fontSize: 12 }} label={{ value: "Ultimate strength Su (MPa, log scale)", angle: -90, position: "insideLeft", fill: c.muted, fontSize: 12 }} /><ZAxis range={[28, 28]} />
          <Tooltip cursor={{ strokeDasharray: "3 3" }} content={({ payload }) => payload?.length ? <div className="rounded-lg border border-line bg-surface p-2 text-xs shadow-card"><div className="font-semibold">{(payload[0].payload as { name: string }).name}</div><div>Density: {fmt(payload[0].payload.x)} kg/m³</div><div>Su: {fmt(payload[0].payload.y)} MPa</div></div> : null} />
          <Legend verticalAlign="top" height={30} formatter={(v: string) => <span style={{ color: c.ink, fontSize: 12 }}>{v}</span>} />
          {groups.map((g) => <Scatter key={g.f} name={shortFamily(g.f)} data={g.pts} fill={style(g.f).color} shape={style(g.f).shape} fillOpacity={0.75} />)}
        </ScatterChart></ResponsiveContainer></div>)}
    </Card>
  );
}

export default function Explorer() {
  const { state } = useHealth(); const cmp = useCompare();
  const [q, setQ] = useState(""); const [family, setFamily] = useState(""); const [standard, setStandard] = useState(""); const [has, setHas] = useState<string[]>([]);
  const [sort, setSort] = useState("name"); const [order, setOrder] = useState<"asc" | "desc">("asc"); const [page, setPage] = useState(1); const [sel, setSel] = useState<string | null>(null);
  const dq = useDebounced(q, 300);
  useEffect(() => setPage(1), [dq, family, standard, has, sort, order]);
  const props = useAsync((s) => cached("properties", () => getProperties(s)), [], state !== "offline");
  const list = useAsync((s) => getMaterials({ q: dq || undefined, family: family || undefined, standard: standard || undefined, has: has.length ? has : undefined, page, page_size: PAGE_SIZE, sort_by: sort, order }, s), [dq, family, standard, has.join(","), sort, order, page], state !== "offline");
  const clear = () => { setQ(""); setFamily(""); setStandard(""); setHas([]); setSort("name"); setOrder("asc"); };
  const units = list.data?.property_units ?? {};
  const filtersOn = !!(q || family || standard || has.length);

  return (
    <div>
      <PageHeader title="Material Explorer" subtitle="Browse the dataset. Every value here is a stored dataset value; blanks mean the dataset has no value (they are never filled in)." />
      <Card className="mb-4"><div className="grid gap-3 md:grid-cols-4">
        <Field label="Search name"><input className="input" aria-label="Search materials" placeholder="e.g. 1045, 6061, brass" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
        <Field label="Family"><select className="select" aria-label="Family filter" value={family} onChange={(e) => setFamily(e.target.value)}><option value="">All families</option>{props.data?.families.map((f) => <option key={f}>{f}</option>)}</select></Field>
        <Field label="Standard"><select className="select" aria-label="Standard filter" value={standard} onChange={(e) => setStandard(e.target.value)}><option value="">All standards</option>{props.data?.standards.map((f) => <option key={f}>{f}</option>)}</select></Field>
        <div className="grid grid-cols-2 gap-2"><Field label="Sort by"><select className="select" aria-label="Sort by" value={sort} onChange={(e) => setSort(e.target.value)}>{SORTS.map((s) => <option key={s.v} value={s.v}>{s.l}</option>)}</select></Field>
          <Field label="Order"><select className="select" aria-label="Sort order" value={order} onChange={(e) => setOrder(e.target.value as "asc" | "desc")}><option value="asc">Ascending</option><option value="desc">Descending</option></select></Field></div>
      </div>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm"><span className="label mb-0 mr-1">Must have value for</span>
          {TABLE_PROPS.map((p) => <label key={p} className={`cursor-pointer rounded-full border px-2.5 py-1 text-xs ${has.includes(p) ? "border-accent bg-accent text-accent-ink" : "border-line"}`}><input type="checkbox" className="sr-only" checked={has.includes(p)} onChange={() => setHas((h) => (h.includes(p) ? h.filter((x) => x !== p) : [...h, p]))} />{p}</label>)}
          {filtersOn && <button className="btn btn-sm ml-auto" onClick={clear}>Clear filters</button>}</div>
      </Card>

      <div className={`grid gap-4 ${sel ? "xl:grid-cols-[minmax(0,1fr)_28rem]" : ""}`}>
        <Card className="min-w-0" title={list.data ? `${fmt(list.data.total, 0)} material${list.data.total === 1 ? "" : "s"}` : "Materials"} subtitle={`Units: ${Object.entries(units).map(([k, u]) => `${k} ${u}`).join(" · ") || "—"}`}>
          {state === "offline" ? <ErrorState error={list.error ?? new Error("The API is offline. Start it with .\\run_api.ps1.")} /> : list.loading && !list.data ? <Loading /> : list.error ? <ErrorState error={list.error} onRetry={list.reload} /> : list.data && (
            list.data.items.length === 0 ? <Empty title="No materials match these filters">Try removing a filter or a “must have value” selection.<div className="mt-3"><button className="btn btn-sm" onClick={clear}>Clear filters</button></div></Empty> : (
              <div className={list.loading ? "opacity-60 transition" : ""}>
                <div className="overflow-x-auto"><table className="w-full" data-testid="materials-table"><thead><tr><th className="th">Material</th><th className="th">Family</th>{TABLE_PROPS.map((p) => <th key={p} className="th text-right">{p}<div className="font-normal normal-case">{units[p]}</div></th>)}<th className="th" /></tr></thead><tbody>
                  {list.data.items.map((m: MaterialSummary) => <tr key={m.id} className={`cursor-pointer hover:bg-surface2 ${sel === m.id ? "bg-surface2" : ""}`} onClick={() => setSel(m.id)}>
                    <td className="td"><button className="text-left font-medium text-accent hover:underline" onClick={(e) => { e.stopPropagation(); setSel(m.id); }}>{m.name}</button><div className="mt-0.5 flex flex-wrap gap-1">{m.data_flags.map((f) => <Badge key={f} tone="warn">{f}</Badge>)}{m.n_dataset_records > 1 && <Badge>{m.n_dataset_records} records</Badge>}</div></td>
                    <td className="td whitespace-nowrap text-muted">{shortFamily(m.family)}</td>
                    {TABLE_PROPS.map((p) => <td key={p} className="td text-right">{m.properties[p] == null ? <span className="text-muted" title="no dataset value">—</span> : fmt(m.properties[p])}</td>)}
                    <td className="td"><button className="btn btn-sm whitespace-nowrap" aria-label={`Add ${m.name} to comparison`} disabled={cmp.has(m.id) || cmp.full} onClick={(e) => { e.stopPropagation(); cmp.add({ id: m.id, name: m.name }); }}>{cmp.has(m.id) ? "Added" : "+ Compare"}</button></td></tr>)}
                </tbody></table></div>
                <div className="mt-3"><Pagination page={list.data.page} totalPages={list.data.total_pages} onPage={setPage} /></div>
              </div>))}
        </Card>
        {sel && <DetailPanel id={sel} onClose={() => setSel(null)} />}
      </div>

      {cmp.items.length > 0 && <div className="mt-3 text-sm text-muted">{cmp.items.length} selected for comparison: {cmp.items.map((i) => i.name).join(", ")}. Open the <Link className="underline" to="/compare">Comparison</Link> page.</div>}
      <div className="mt-4"><Ashby families={props.data?.families ?? []} /></div>
      <div className="mt-4"><Disclosures items={props.data?.disclosures ?? []} title="Dataset disclosures" /></div>
    </div>
  );
}
