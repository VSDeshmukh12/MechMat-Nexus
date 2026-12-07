import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAsync } from "../hooks/useAsync";
import { useChartColors } from "../hooks/useTheme";
import { useFamilyStyle } from "../lib/families";
import { useHealth } from "../context/HealthContext";
import { cached } from "../api/cache";
import { getMaterials, getPerformance, getProperties } from "../api/endpoints";
import { Badge, Callout, Card, Disclosures, ErrorState, Loading, PageHeader, Stat } from "../components/ui";
import { fmt, pct, r2Reading, shortFamily } from "../lib/format";

export default function Dashboard() {
  const { health, state } = useHealth(); const c = useChartColors();
  const props = useAsync((s) => cached("properties", () => getProperties(s)), [], state !== "offline");
  const perf = useAsync((s) => cached("perf", () => getPerformance({}, s)), [], state !== "offline");
  const fams = props.data?.families ?? [];
  const counts = useAsync(async (s) => {
    const [all, ...per] = await Promise.all([getMaterials({ page_size: 1 }, s), ...fams.map((f) => getMaterials({ family: f, page_size: 1 }, s))]);
    return { total: all.total, byFamily: fams.map((f, i) => ({ family: f, n: per[i].total })) };
  }, [fams.join("|")], fams.length > 0);
  const famStyle = useFamilyStyle(fams);

  if (state === "offline") return <><PageHeader title="Dashboard" /><ErrorState error={new (class extends Error {})("Start the API with .\\run_api.ps1, then press Recheck above.")} title="No data to show — the API is offline" /></>;
  const coverage = (props.data?.properties ?? []).map((p) => ({ name: p.code.replace("_per_Ro", "/Ro"), label: p.label, share: p.share_of_alternatives, n: p.alternatives_with_value, derived: p.derived }));
  const perfRows = (perf.data?.tasks ?? []).map((t) => ({ task: t.task, r2: t.best.cv_grouped.R2_mean ?? 0, base: t.baseline.cv_grouped.R2_mean ?? 0, model: t.best_model, kind: t.kind }));

  const lo = Math.min(0, ...perfRows.flatMap((r) => [r.r2, r.base])); const r2Min = Math.floor(lo * 4) / 4; const r2Ticks = Array.from({ length: Math.round((1 - r2Min) / 0.25) + 1 }, (_, i) => r2Min + i * 0.25);
  return (
    <div>
      <PageHeader title="Dashboard" subtitle="Live overview of the dataset, the trained models and the service. Every number on this page is read from the API." />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Service" value={state === "ok" ? "Healthy" : state === "degraded" ? "Degraded" : state === "unavailable" ? "No data" : "…"} tone={state === "ok" ? "good" : state === "loading" ? undefined : state === "degraded" ? "warn" : "bad"} hint={health ? `API v${health.api_version} · up ${Math.round(health.uptime_seconds)} s` : undefined} />
        <Stat label="Materials" value={counts.data ? fmt(counts.data.total, 0) : "…"} hint="unique alternatives (duplicates merged)" />
        <Stat label="Material families" value={fams.length || "…"} hint="derived grouping, see About" />
        <Stat label="Prediction tasks" value={props.data ? props.data.prediction_tasks.length : "…"} hint={health ? `${Object.values(health.models).filter((m) => m.loaded).length} models loaded` : undefined} />
      </div>

      {health && health.warnings.length > 0 && <div className="mt-4"><Callout tone="warn" title={`Service warnings (scikit-learn ${health.sklearn_runtime_version} installed)`}><ul className="list-disc pl-5">{health.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul></Callout></div>}

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Materials per family" subtitle="Count of unique materials in each derived family">
          {counts.loading ? <Loading /> : counts.error ? <ErrorState error={counts.error} onRetry={counts.reload} /> : counts.data && (
            <div className="h-64" data-testid="chart-family"><ResponsiveContainer><BarChart data={counts.data.byFamily.map((d) => ({ ...d, name: shortFamily(d.family) }))} layout="vertical" margin={{ left: 8, right: 36 }}>
              <CartesianGrid horizontal={false} /><XAxis type="number" tick={{ fontSize: 12 }} /><YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 12 }} />
              <Tooltip formatter={(v: number) => [v, "materials"]} cursor={{ fill: c.line, opacity: 0.3 }} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} />
              <Bar dataKey="n" radius={[0, 4, 4, 0]} barSize={22}>{counts.data.byFamily.map((d) => <Cell key={d.family} fill={famStyle(d.family).color} />)}<LabelList dataKey="n" position="right" style={{ fill: c.ink, fontSize: 12 }} /></Bar>
            </BarChart></ResponsiveContainer></div>)}
        </Card>
        <Card title="Property coverage" subtitle="Share of unique materials that have a dataset value for each property (missing values are never filled)">
          {props.loading ? <Loading /> : props.error ? <ErrorState error={props.error} onRetry={props.reload} /> : (
            <div className="h-64" data-testid="chart-coverage"><ResponsiveContainer><BarChart data={coverage} margin={{ top: 16, right: 8 }}>
              <CartesianGrid vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 11 }} interval={0} /><YAxis domain={[0, 1]} tickFormatter={(v) => pct(v)} tick={{ fontSize: 12 }} />
              <Tooltip formatter={(v: number, _n, p) => [`${pct(v, 1)} (${p.payload.n} materials)${p.payload.derived ? " · derived" : ""}`, p.payload.label]} cursor={{ fill: c.line, opacity: 0.3 }} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} />
              <Bar dataKey="share" fill={c.dataset} radius={[4, 4, 0, 0]} maxBarSize={36}><LabelList dataKey="share" position="top" formatter={(v: number) => pct(v)} style={{ fill: c.ink, fontSize: 11 }} /></Bar>
            </BarChart></ResponsiveContainer></div>)}
        </Card>
      </div>

      <Card className="mt-4" title="Model accuracy (grouped cross-validation R²)" subtitle="Best model per task vs. a predict-the-mean baseline. Higher is better; 0 = no better than the mean. These are estimates of typical-case performance, not guarantees.">
        {perf.loading ? <Loading /> : perf.error ? <ErrorState error={perf.error} onRetry={perf.reload} /> : (
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="h-72" data-testid="chart-model-r2"><ResponsiveContainer><BarChart data={perfRows} margin={{ top: 16, right: 8, bottom: 28 }}>
              <CartesianGrid vertical={false} /><XAxis dataKey="task" tick={{ fontSize: 10 }} interval={0} angle={-20} textAnchor="end" height={50} /><YAxis domain={[r2Min, 1]} ticks={r2Ticks} tickFormatter={(v: number) => v.toFixed(2)} tick={{ fontSize: 12 }} />
              <Tooltip formatter={(v: number, n) => [v.toFixed(3), n === "r2" ? "Best model R²" : "Baseline R²"]} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} cursor={{ fill: c.line, opacity: 0.3 }} />
              <Bar name="Best model R²" dataKey="r2" fill={c.estimate} radius={[4, 4, 0, 0]} maxBarSize={26} /><Bar name="Baseline R²" dataKey="base" fill={c.muted} radius={[4, 4, 0, 0]} maxBarSize={26} />
            </BarChart></ResponsiveContainer>
              <div className="mt-1 flex gap-4 text-xs text-muted"><span><i className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: c.estimate }} />Best model</span><span><i className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: c.muted }} />Mean baseline</span></div></div>
            <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className="th">Task</th><th className="th">Model</th><th className="th">CV R²</th><th className="th">Reading</th></tr></thead><tbody>
              {perfRows.map((r) => { const rd = r2Reading(r.r2); return <tr key={r.task}><td className="td">{r.task}</td><td className="td">{r.model}</td><td className="td">{r.r2.toFixed(3)}</td><td className="td"><Badge tone={rd.tone}>{rd.text}</Badge></td></tr>; })}
            </tbody></table><p className="mt-2 text-xs text-muted">R² for tasks that use few inputs, or cross a family boundary, is weaker than it looks — see <Link className="underline" to="/explain">Explainable AI</Link> for leave-one-family-out results.</p></div>
          </div>)}
      </Card>

      <div className="mt-4"><Disclosures items={props.data?.disclosures ?? []} title="Dataset disclosures" /></div>
    </div>
  );
}
