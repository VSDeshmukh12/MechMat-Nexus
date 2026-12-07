import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from "recharts";
import { useAsync } from "../hooks/useAsync";
import { useChartColors } from "../hooks/useTheme";
import { useFamilyStyle } from "../lib/families";
import { useHealth } from "../context/HealthContext";
import { useCompare } from "../context/CompareContext";
import { cached } from "../api/cache";
import { getProperties, postRecommend } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { Constraint, Criterion, PropertyCode, PropertyInfo, RecommendResponse, RankedItem } from "../api/types";
import { Badge, Callout, Card, DatasetBadge, Disclosures, Empty, ErrorState, Field, Loading, PageHeader, Spinner } from "../components/ui";
import { fixed, fmt, shortFamily } from "../lib/format";

interface CRow { property: PropertyCode; weight: number; direction: "" | "benefit" | "cost" }
interface KRow { property: PropertyCode; min: string; max: string }

function Funnel({ f }: { f: Record<string, number> }) {
  const steps: [string, string][] = [["records_in_dataset", "Dataset records"], ["unique_alternatives", "Unique materials"], ["passed_constraints", "Pass all constraints"], ["ranked", "Ranked"]];
  const max = f.unique_alternatives || 1;
  return <div className="space-y-2" data-testid="funnel">{steps.map(([k, l]) => f[k] === undefined ? null : <div key={k}><div className="flex justify-between text-xs"><span>{l}</span><b>{fmt(f[k], 0)}</b></div><div className="h-2 rounded bg-surface2"><div className="h-2 rounded bg-accent" style={{ width: `${Math.max(1, Math.min(100, (f[k] / max) * 100))}%` }} /></div></div>)}
    <ul className="mt-2 space-y-0.5 text-xs text-muted"><li>Failed a constraint: {fmt(f.failed_constraints, 0)}</li><li>Excluded only because a constrained property has no dataset value: {fmt(f.excluded_only_because_property_missing, 0)}</li><li>Not ranked (missing a ranking criterion value): {fmt(f.not_ranked_missing_criterion_values, 0)}</li></ul></div>;
}

function Sensitivity({ r, topIds }: { r: RecommendResponse; topIds: string[] }) {
  const c = useChartColors(); const s = r.sensitivity; const [prop, setProp] = useState<string>("");
  if (!s.available) return <Callout tone="neutral" title="Sensitivity not available">{s.reason ?? "Not requested."}</Callout>;
  const oat = s.one_at_a_time ?? {}; const keys = Object.keys(oat); const k = prop && oat[prop] ? prop : keys[0]; const o = oat[k];
  const names = Object.keys(o?.rank_of_tracked ?? {});
  const data = o ? o.weights.map((w, i) => ({ w, ...Object.fromEntries(names.map((n) => [n, o.rank_of_tracked[n][i]])) })) : [];
  const stab = s.monte_carlo?.stability ?? [];
  return (
    <div className="space-y-4" data-testid="sensitivity">
      {s.summary && <Callout title="Summary">{s.summary}</Callout>}
      <div className="grid gap-6 2xl:grid-cols-2">
        <div><div className="label">Rank stability under random weights ({s.method?.n_samples} samples, seed {s.method?.seed})</div><div className="overflow-x-auto"><table className="w-full text-xs"><thead><tr><th className="th">Material</th><th className="th">Base</th><th className="th">% rank 1</th><th className="th">% top 3</th><th className="th">Rank range (5–95%)</th></tr></thead><tbody>
          {stab.map((x) => <tr key={x.name}><td className="td">{x.name}</td><td className="td">{x.base_rank}</td><td className="td">{(x.share_rank1 * 100).toFixed(0)}%</td><td className="td">{(x.share_top3 * 100).toFixed(0)}%</td><td className="td">{x.rank_p05}–{x.rank_p95}</td></tr>)}</tbody></table></div><p className="mt-1 text-xs text-muted">{s.monte_carlo?.note}</p></div>
        <div><div className="mb-1 flex items-center gap-2"><span className="label mb-0">Vary the weight of</span><select aria-label="Sensitivity property" className="select !w-auto" value={k} onChange={(e) => setProp(e.target.value)}>{keys.map((x) => <option key={x}>{x}</option>)}</select></div>
          <div className="h-64" data-testid="chart-sensitivity"><ResponsiveContainer><LineChart data={data} margin={{ right: 12, top: 8 }}><CartesianGrid /><XAxis dataKey="w" tick={{ fontSize: 11 }} label={{ value: `weight on ${k} (others rescaled)`, position: "bottom", offset: -2, fontSize: 11, fill: c.muted }} height={40} />
            <YAxis reversed allowDecimals={false} tick={{ fontSize: 11 }} label={{ value: "rank", angle: -90, position: "insideLeft", fontSize: 11, fill: c.muted }} /><Tooltip contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} /><Legend wrapperStyle={{ fontSize: 11 }} />
            {names.map((n, i) => <Line key={n} type="stepAfter" dataKey={n} stroke={c.series[i % c.series.length]} strokeWidth={2} dot={{ r: 3 }} />)}</LineChart></ResponsiveContainer></div><p className="text-xs text-muted">Lower rank number = better. Tracked: top {topIds.length} materials.</p></div>
      </div>
    </div>
  );
}

function ResultCard({ it, units, famStyle, onCmp, inCmp }: { it: RankedItem; units: Record<string, string>; famStyle: (f: string) => { color: string }; onCmp: () => void; inCmp: boolean }) {
  return (
    <article className="card p-4" data-testid="rank-card">
      <div className="flex flex-wrap items-start gap-3"><div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent text-sm font-bold text-accent-ink">{it.rank}</div>
        <div className="min-w-0 flex-1"><h3 className="font-semibold">{it.name}</h3><div className="mt-1 flex flex-wrap items-center gap-1.5"><span className="inline-flex items-center gap-1 text-xs text-muted"><i className="h-2 w-2 rounded-full" style={{ background: famStyle(it.family).color }} />{shortFamily(it.family)}</span><DatasetBadge />{it.n_dataset_records > 1 && <Badge>{it.n_dataset_records} records merged</Badge>}</div></div>
        <div className="text-right"><div className="text-xs text-muted">TOPSIS score</div><div className="text-xl font-bold" data-testid="score">{fixed(it.topsis_score, 3)}</div></div></div>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">{it.criterion_scores.map((c) => <div key={c.property} className="rounded-lg bg-surface2 p-2 text-xs"><div className="text-muted">{c.property} · weight {(c.weight * 100).toFixed(0)}%</div><div className="text-sm font-semibold">{fmt(c.value)} {c.unit}</div>
        <div className="mt-1 h-1.5 rounded bg-line"><div className="h-1.5 rounded bg-accent" style={{ width: `${(c.position_0_to_1 ?? 0) * 100}%` }} /></div><div className="mt-0.5 text-[10px] text-muted">position between worst ({fmt(c.worst_in_set)}) and best ({fmt(c.best_in_set)}) of qualifying set</div></div>)}</div>
      <p className="mt-3 text-sm">{it.explanation}</p>
      {it.constraints_satisfied.length > 0 && <ul className="mt-2 flex flex-wrap gap-1.5">{it.constraints_satisfied.map((c, i) => <li key={i}><Badge tone={c.satisfied ? "good" : "bad"}>{c.satisfied ? "✓" : "✗"} {c.property} {c.requirement}{c.margin_pct != null ? ` (margin ${c.margin_pct.toFixed(0)}%)` : ""}</Badge></li>)}</ul>}
      {it.notes.length > 0 && <ul className="mt-2 list-disc pl-5 text-xs text-warn">{it.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
      <div className="mt-3 flex gap-2"><button className="btn btn-sm" onClick={onCmp} disabled={inCmp}>{inCmp ? "In comparison" : "+ Compare"}</button></div>
      <span className="hidden">{Object.keys(units).length}</span>
    </article>
  );
}

export default function Recommend() {
  const { state } = useHealth(); const c = useChartColors(); const cmp = useCompare();
  const props = useAsync((s) => cached("properties", () => getProperties(s)), [], state !== "offline");
  const P: PropertyInfo[] = props.data?.properties ?? []; const byCode = (k: string) => P.find((p) => p.code === k);
  const [crit, setCrit] = useState<CRow[]>([{ property: "Su", weight: 3, direction: "" }, { property: "Ro", weight: 2, direction: "" }]);
  const [cons, setCons] = useState<KRow[]>([{ property: "Su", min: "400", max: "" }]);
  const [fams, setFams] = useState<string[]>([]); const [topN, setTopN] = useState(10); const [sens, setSens] = useState(true);
  const [res, setRes] = useState<RecommendResponse | null>(null); const [err, setErr] = useState<ApiError | null>(null); const [busy, setBusy] = useState(false);
  const famStyle = useFamilyStyle(props.data?.families ?? []);
  const totalW = crit.reduce((a, x) => a + x.weight, 0);
  const problems = useMemo(() => {
    const p: string[] = []; if (!crit.length) p.push("Add at least one ranking criterion.");
    if (new Set(crit.map((x) => x.property)).size !== crit.length) p.push("Each ranking criterion can only be used once.");
    cons.forEach((k, i) => { const lo = k.min.trim() === "" ? null : Number(k.min), hi = k.max.trim() === "" ? null : Number(k.max);
      if (lo === null && hi === null) p.push(`Constraint ${i + 1}: enter a minimum and/or maximum.`); else if ((lo !== null && !Number.isFinite(lo)) || (hi !== null && !Number.isFinite(hi))) p.push(`Constraint ${i + 1}: enter numbers only.`); else if (lo !== null && hi !== null && lo > hi) p.push(`Constraint ${i + 1}: minimum is above maximum.`); });
    return p;
  }, [crit, cons]);

  async function run() {
    setBusy(true); setErr(null);
    const body = { criteria: crit.map((x): Criterion => ({ property: x.property, weight: x.weight, ...(x.direction ? { direction: x.direction } : {}) })),
      constraints: cons.map((k): Constraint => ({ property: k.property, ...(k.min.trim() !== "" ? { min: Number(k.min) } : {}), ...(k.max.trim() !== "" ? { max: Number(k.max) } : {}) })),
      families: fams.length ? fams : null, top_n: topN, sensitivity: sens, sensitivity_samples: 300 };
    try { setRes(await postRecommend(body)); } catch (e) { setErr(e instanceof ApiError ? e : new ApiError("network", String(e))); setRes(null); } finally { setBusy(false); }
  }
  if (state === "offline") return <><PageHeader title="Material Recommendation" /><ErrorState error={new Error("The API is offline. Start it with .\\run_api.ps1 and press Recheck.")} title="Recommendations need the API" /></>;
  const usedC = new Set(crit.map((x) => x.property));
  const chart = (res?.ranking ?? []).map((r) => ({ name: r.name.replace("ANSI ", "").replace(" Alloy", ""), score: r.topsis_score ?? 0, family: r.family, rank: r.rank }));

  return (
    <div>
      <PageHeader title="Material Recommendation" subtitle="Two separate steps: mandatory constraints remove materials first; then TOPSIS ranks the survivors using your weighted criteria. Only dataset values are used — nothing is predicted, imputed or priced." />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,28rem)_1fr]">
        <div className="space-y-4">
          <Card title="1 · Mandatory constraints" subtitle="Hard requirements. A material that fails any one is removed.">
            <div className="space-y-2" data-testid="constraints">{cons.map((k, i) => (
              <div key={i} className="grid grid-cols-[1fr_5rem_5rem_auto] items-end gap-2"><Field label="Property"><select className="select" aria-label={`Constraint ${i + 1} property`} value={k.property} onChange={(e) => setCons(cons.map((x, j) => j === i ? { ...x, property: e.target.value as PropertyCode } : x))}>{P.filter((p) => p.can_be_constraint).map((p) => <option key={p.code} value={p.code}>{p.code} ({p.unit})</option>)}</select></Field>
                <Field label="Min"><input className="input" aria-label={`Constraint ${i + 1} min`} inputMode="decimal" value={k.min} onChange={(e) => setCons(cons.map((x, j) => j === i ? { ...x, min: e.target.value } : x))} /></Field>
                <Field label="Max"><input className="input" aria-label={`Constraint ${i + 1} max`} inputMode="decimal" value={k.max} onChange={(e) => setCons(cons.map((x, j) => j === i ? { ...x, max: e.target.value } : x))} /></Field>
                <button className="btn btn-sm" aria-label={`Remove constraint ${i + 1}`} onClick={() => setCons(cons.filter((_, j) => j !== i))}>✕</button></div>))}
              <button className="btn btn-sm" onClick={() => setCons([...cons, { property: "Ro", min: "", max: "" }])}>+ Add constraint</button>
              <p className="text-xs text-muted">If a material has no dataset value for a constrained property it is excluded and the reason is reported.</p></div>
          </Card>
          <Card title="2 · Ranking criteria & weights" subtitle="Direction comes from the property (strength = higher is better, density = lower is better) unless you override it.">
            <div className="space-y-3" data-testid="criteria">{crit.map((x, i) => { const info = byCode(x.property); return (
              <div key={i} className="rounded-lg border border-line p-2"><div className="grid grid-cols-[1fr_auto] items-end gap-2"><Field label="Criterion"><select className="select" aria-label={`Criterion ${i + 1} property`} value={x.property} onChange={(e) => setCrit(crit.map((y, j) => j === i ? { ...y, property: e.target.value as PropertyCode } : y))}>{P.filter((p) => p.can_be_ranking_criterion && (p.code === x.property || !usedC.has(p.code))).map((p) => <option key={p.code} value={p.code}>{p.code} — {p.label}</option>)}</select></Field>
                <button className="btn btn-sm" aria-label={`Remove criterion ${i + 1}`} onClick={() => setCrit(crit.filter((_, j) => j !== i))}>✕</button></div>
                <div className="mt-2 grid grid-cols-[1fr_auto] items-center gap-3"><label className="flex items-center gap-2 text-xs"><span className="w-20 text-muted">Weight {x.weight} <b className="text-ink">({totalW ? Math.round((x.weight / totalW) * 100) : 0}%)</b></span><input type="range" min={1} max={10} step={1} className="w-full accent-[rgb(var(--accent))]" aria-label={`Criterion ${i + 1} weight`} value={x.weight} onChange={(e) => setCrit(crit.map((y, j) => j === i ? { ...y, weight: Number(e.target.value) } : y))} /></label>
                  <select className="select !w-auto text-xs" aria-label={`Criterion ${i + 1} direction`} value={x.direction} onChange={(e) => setCrit(crit.map((y, j) => j === i ? { ...y, direction: e.target.value as CRow["direction"] } : y))}><option value="">Default ({info?.direction ?? "…"})</option><option value="benefit">Higher is better</option><option value="cost">Lower is better</option></select></div>
                {info && info.share_of_alternatives < 0.9 && <p className="mt-1 text-xs text-warn">Only {(info.share_of_alternatives * 100).toFixed(0)}% of materials have {x.property}; the others cannot be ranked (never filled in).</p>}</div>); })}
              <button className="btn btn-sm" disabled={crit.length >= P.filter((p) => p.can_be_ranking_criterion).length} onClick={() => { const n = P.find((p) => p.can_be_ranking_criterion && !usedC.has(p.code)); if (n) setCrit([...crit, { property: n.code, weight: 1, direction: "" }]); }}>+ Add criterion</button></div>
          </Card>
          <Card title="3 · Options">
            <div className="space-y-3"><div><div className="label">Limit to families (none = all)</div><div className="flex flex-wrap gap-1.5">{(props.data?.families ?? []).map((f) => <label key={f} className={`cursor-pointer rounded-full border px-2.5 py-1 text-xs ${fams.includes(f) ? "border-accent bg-accent text-accent-ink" : "border-line"}`}><input type="checkbox" className="sr-only" checked={fams.includes(f)} onChange={() => setFams((x) => x.includes(f) ? x.filter((y) => y !== f) : [...x, f])} />{shortFamily(f)}</label>)}</div></div>
              <div className="grid grid-cols-2 gap-2"><Field label="Show top"><select className="select" aria-label="Top N" value={topN} onChange={(e) => setTopN(Number(e.target.value))}>{[5, 10, 20, 50].map((n) => <option key={n} value={n}>{n}</option>)}</select></Field><label className="mt-6 flex items-center gap-2 text-sm"><input type="checkbox" checked={sens} onChange={(e) => setSens(e.target.checked)} />Sensitivity analysis</label></div>
              {problems.length > 0 && <Callout tone="warn" title="Fix before running"><ul className="list-disc pl-5">{problems.map((p, i) => <li key={i}>{p}</li>)}</ul></Callout>}
              <button className="btn btn-primary w-full" disabled={busy || problems.length > 0 || props.loading} onClick={run}>{busy ? <><Spinner className="h-4 w-4" />Ranking…</> : "Find materials"}</button></div>
          </Card>
        </div>

        <div className="min-w-0 space-y-4">
          {err && <ErrorState error={err} title="The API rejected this request" />}
          {busy && !res && <Loading label="Running TOPSIS…" />}
          {!res && !err && !busy && <Card><p className="text-sm text-muted">Set your constraints and weights, then press <b>Find materials</b>.</p></Card>}
          {res && (<>
            {res.messages.length > 0 && <Callout tone="warn" title="Notes from the engine"><ul className="list-disc pl-5">{res.messages.map((m, i) => <li key={i}>{m}</li>)}</ul></Callout>}
            <div className="grid gap-4 md:grid-cols-[18rem_1fr]">
              <Card title="Selection funnel"><Funnel f={res.funnel} /></Card>
              <Card title="Weights used" subtitle={res.method}><div className="overflow-x-auto"><table className="w-full text-xs"><thead><tr><th className="th">Criterion</th><th className="th">Direction</th><th className="th">Weight</th><th className="th">Have value</th></tr></thead><tbody>{res.criteria.map((k) => <tr key={k.property}><td className="td">{k.label} ({k.unit}){k.derived && " · derived"}</td><td className="td">{k.direction === "benefit" ? "higher better" : "lower better"}{k.direction_overridden && " (overridden)"}</td><td className="td">{(k.weight_normalized * 100).toFixed(0)}%</td><td className="td">{k.candidates_with_value}{k.missing_among_candidates > 0 && <span className="text-warn"> · {k.missing_among_candidates} missing</span>}</td></tr>)}</tbody></table></div></Card>
            </div>
            {res.ranking.length === 0 ? <Empty title="No material passes your constraints">Loosen a constraint (see the funnel) or remove a family filter.</Empty> : (<>
              <Card title={`Ranking — top ${res.ranking.length} of ${res.total_ranked}`} subtitle="TOPSIS closeness: 1 = best possible among the qualifying set, 0 = worst. It is relative to this set, not an absolute quality score.">
                <div className="h-72" data-testid="chart-scores"><ResponsiveContainer><BarChart data={chart} layout="vertical" margin={{ left: 8, right: 24 }}><CartesianGrid horizontal={false} /><XAxis type="number" domain={[0, 1]} tick={{ fontSize: 11 }} /><YAxis type="category" dataKey="name" width={170} tick={{ fontSize: 10 }} interval={0} />
                  <Tooltip formatter={(v: number) => [v.toFixed(3), "TOPSIS score"]} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} cursor={{ fill: c.line, opacity: 0.3 }} /><Bar dataKey="score" radius={[0, 4, 4, 0]} barSize={14}>{chart.map((d) => <Cell key={d.rank} fill={famStyle(d.family).color} />)}</Bar></BarChart></ResponsiveContainer></div>
                <div className="mt-1 flex flex-wrap gap-3 text-xs text-muted">{(props.data?.families ?? []).map((f) => <span key={f}><i className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: famStyle(f).color }} />{shortFamily(f)}</span>)}</div>
              </Card>
              <div className="space-y-3" data-testid="ranking">{res.ranking.map((it) => <ResultCard key={it.alt_id} it={it} units={res.criteria.reduce((a, k) => ({ ...a, [k.property]: k.unit }), {})} famStyle={famStyle} inCmp={cmp.has(it.alt_id)} onCmp={() => cmp.add({ id: it.alt_id, name: it.name })} />)}</div>
              {cmp.items.length >= 2 && <Link className="btn btn-sm" to="/compare">Compare {cmp.items.length} selected →</Link>}
            </>)}
            <Card title="Sensitivity: how much do the weights matter?"><Sensitivity r={res} topIds={res.ranking.map((x) => x.alt_id)} /></Card>
            {(res.not_rankable.length > 0 || (res.excluded?.length ?? 0) > 0) && <Card title="Not ranked"><div className="space-y-2 text-sm">{res.not_rankable.length > 0 && <p>{res.not_rankable.length}{res.not_rankable_truncated ? "+" : ""} material(s) pass the constraints but lack a value for a ranking criterion, e.g. {res.not_rankable.slice(0, 3).map((x) => `${x.name} (missing ${x.missing_criteria.join(", ")})`).join("; ")}.</p>}</div></Card>}
            <Disclosures items={res.disclosures} title="Method and data limitations" />
          </>)}
          <Card title="How TOPSIS works (plain language)"><ol className="list-decimal space-y-1 pl-5 text-sm text-muted"><li><b className="text-ink">Filter:</b> drop every material that breaks a mandatory constraint.</li><li><b className="text-ink">Normalise:</b> put each criterion on a comparable scale (vector normalisation), so MPa and kg/m³ can be combined.</li><li><b className="text-ink">Weight:</b> multiply by your weights (shown as percentages).</li><li><b className="text-ink">Ideal & worst:</b> find the best value per criterion (highest for benefits, lowest for costs) and the worst.</li><li><b className="text-ink">Score:</b> closeness = distance to worst ÷ (distance to ideal + distance to worst).</li></ol><p className="mt-2 text-xs text-muted">Weights are your judgement, not a physical law: change them and the order can change — that is what the sensitivity section shows.</p></Card>
        </div>
      </div>
    </div>
  );
}
