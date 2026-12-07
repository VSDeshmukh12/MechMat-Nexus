import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis } from "recharts";
import { useAsync } from "../hooks/useAsync";
import { useChartColors } from "../hooks/useTheme";
import { useHealth } from "../context/HealthContext";
import { cached } from "../api/cache";
import { getAllMaterials, getPerformance, getProperties, postPredict } from "../api/endpoints";
import { Badge, Callout, Card, ErrorState, Field, Loading, PageHeader } from "../components/ui";
import { fixed, fmt, r2Reading, shortFamily } from "../lib/format";

function ResponseCurve({ families }: { families: string[] }) {
  const c = useChartColors(); const [family, setFamily] = useState("");
  useEffect(() => { if (!family && families.length) setFamily(families[0]); }, [families, family]);
  const props = useAsync((s) => cached("properties", () => getProperties(s)), []);
  const spec = props.data?.prediction_tasks.find((t) => t.task === "Sy_from_Su")?.numeric_inputs.Su;
  const mats = useAsync((s) => getAllMaterials(s), []);
  const curve = useAsync(async (s) => {
    const fm = (mats.data ?? []).filter((m) => m.family === family && m.properties.Su != null);
    const lo = Math.min(...fm.map((m) => m.properties.Su as number)), hi = Math.max(...fm.map((m) => m.properties.Su as number)); const n = 20;
    const xs = Array.from({ length: n }, (_, i) => lo + ((hi - lo) * i) / (n - 1));
    const ys = await Promise.all(xs.map((x) => postPredict({ task: "Sy_from_Su", inputs: { Su: x }, family, heat_treatment_class: "unspecified", allow_family_defaults: true }, s)));
    return xs.map((x, i) => ({ x, y: ys[i].predicted_value }));
  }, [family, mats.data, spec?.training_min], !!family && !!mats.data && fam_ok(mats.data, family));
  const pts = (mats.data ?? []).filter((m) => m.family === family && m.properties.Su != null && m.properties.Sy != null).map((m) => ({ x: m.properties.Su as number, y: m.properties.Sy as number, name: m.name }));
  return (
    <Card title="Response curve: what the Sy model does as Su changes" subtitle="Model line = repeated calls to the real /api/predict endpoint (other inputs left at family defaults). Dots = actual dataset values for the chosen family. Where the line departs from the dots, the model is estimating, not reproducing.">
      <div className="mb-3 max-w-xs"><Field label="Family"><select className="select" aria-label="Curve family" value={family} onChange={(e) => setFamily(e.target.value)}>{families.map((f) => <option key={f} value={f}>{f}</option>)}</select></Field></div>
      {mats.loading || curve.loading ? <Loading label="Computing curve through the API…" /> : mats.error ? <ErrorState error={mats.error} onRetry={mats.reload} /> : curve.error ? <ErrorState error={curve.error} onRetry={curve.reload} /> : curve.data && (
        <div className="h-80" data-testid="chart-curve"><ResponsiveContainer><ComposedChart margin={{ top: 8, right: 16, bottom: 24, left: 8 }}><CartesianGrid /><XAxis type="number" dataKey="x" domain={["auto", "auto"]} tick={{ fontSize: 11 }} label={{ value: "Ultimate strength Su (MPa)", position: "bottom", offset: 6, fontSize: 12, fill: c.muted }} />
          <YAxis type="number" dataKey="y" domain={["auto", "auto"]} tick={{ fontSize: 11 }} label={{ value: "Yield strength Sy (MPa)", angle: -90, position: "insideLeft", fontSize: 12, fill: c.muted }} /><Tooltip formatter={(v: number) => fmt(v)} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} />
          <Legend verticalAlign="top" height={28} />
          <Scatter name="Dataset values" data={pts} fill={c.dataset} fillOpacity={0.55} shape="circle" /><Line name="Model estimate" data={curve.data} dataKey="y" stroke={c.estimate} strokeWidth={2.5} strokeDasharray="6 3" dot={{ r: 3, fill: c.estimate }} type="monotone" /></ComposedChart></ResponsiveContainer></div>)}
      <p className="mt-2 text-xs text-muted">Solid-blue dots are dataset measurements; the orange dashed line is model output. Heat-treatment is fixed at “unspecified”.</p>
    </Card>
  );
}
const fam_ok = (m: { family: string; properties: { Su: number | null } }[], f: string) => m.some((x) => x.family === f && x.properties.Su != null);

export default function Explain() {
  const { state } = useHealth(); const c = useChartColors();
  const perf = useAsync((s) => getPerformance({ include_all_models: true }, s), [], state !== "offline");
  const props = useAsync((s) => cached("properties", () => getProperties(s)), [], state !== "offline");
  const [task, setTask] = useState("");
  useEffect(() => { if (!task && perf.data?.tasks.length) setTask(perf.data.tasks[0].task); }, [perf.data, task]);
  const t = perf.data?.tasks.find((x) => x.task === task);
  const imp = useMemo(() => (t?.permutation_importance ?? []).slice().sort((a, b) => b.rmse_increase_mean - a.rmse_increase_mean), [t]);
  if (state === "offline") return <><PageHeader title="Explainable AI" /><ErrorState error={new Error("The API is offline. Start it with .\\run_api.ps1 and press Recheck.")} title="Model explanations need the API" /></>;
  const rd = r2Reading(t?.best.cv_grouped.R2_mean);
  return (
    <div>
      <PageHeader title="Explainable AI" subtitle="How much to trust each model, and what it relies on. Explanations here come from permutation importance, leave-one-family-out tests and a live response curve. (SHAP is not used: it is not installed in this project.)" />
      {perf.loading ? <Loading /> : perf.error ? <ErrorState error={perf.error} onRetry={perf.reload} /> : t && (
        <div className="space-y-4">
          <Card><div className="grid items-end gap-3 md:grid-cols-[18rem_1fr]"><Field label="Prediction task"><select className="select" aria-label="Task" value={task} onChange={(e) => setTask(e.target.value)}>{perf.data!.tasks.map((x) => <option key={x.task}>{x.task}</option>)}</select></Field>
            <div className="flex flex-wrap items-center gap-2 text-sm"><Badge tone="estimate">{t.result_label}</Badge><Badge>{t.best_model}</Badge><Badge>{t.n_rows_used} rows</Badge><Badge tone={rd.tone}>CV R² {fixed(t.best.cv_grouped.R2_mean, 3)} · {rd.text}</Badge><Badge>shuffled-target R² {fixed(t.shuffled_target_check_r2, 3)}</Badge></div></div>
            <p className="mt-2 text-xs text-muted">Model chosen by: {t.selection_rule}. Shuffled-target R² near 0 (or negative) is the sanity check that the model is not finding patterns in noise.</p></Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="What the model relies on (permutation importance)" subtitle="How much the error (RMSE) rises when one input is scrambled. Bigger = the model depends on it more. This describes the model, not physical cause and effect.">
              {imp.length === 0 ? <p className="text-sm text-muted">No importance values for this task.</p> : <div className="h-64" data-testid="chart-importance"><ResponsiveContainer><BarChart data={imp} layout="vertical" margin={{ left: 8, right: 24 }}><CartesianGrid horizontal={false} /><XAxis type="number" tick={{ fontSize: 11 }} unit={` ${t.unit}`} /><YAxis type="category" dataKey="feature" width={110} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number) => [`${fmt(v)} ${t.unit}`, "RMSE increase"]} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} cursor={{ fill: c.line, opacity: 0.3 }} /><Bar dataKey="rmse_increase_mean" fill={c.estimate} radius={[0, 4, 4, 0]} barSize={16} /></BarChart></ResponsiveContainer></div>}
              {t.high_dependence_inputs.length > 0 && <p className="mt-2 text-xs text-muted">High-dependence inputs (the answer is largely determined by these): {t.high_dependence_inputs.join(", ")}.</p>}
            </Card>
            <Card title="Does it work on a family it has not seen? (leave-one-family-out)" subtitle="Train without one family, test on it. R² below 0 = worse than always guessing that family's average.">
              <div className="h-64" data-testid="chart-lofo"><ResponsiveContainer><BarChart data={t.leave_one_family_out.map((x) => ({ ...x, name: shortFamily(x.held_out_family) }))} margin={{ top: 16, right: 8 }}><CartesianGrid vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 10 }} interval={0} /><YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number, _n, p) => [`R² ${v.toFixed(3)} · MAE ${fmt(p.payload.MAE)} ${t.unit} · ${p.payload.n_test} test records`, "Held-out family"]} contentStyle={{ background: c.surface, border: `1px solid ${c.line}`, color: c.ink }} cursor={{ fill: c.line, opacity: 0.3 }} />
                <Bar dataKey="R2" radius={[4, 4, 0, 0]} maxBarSize={36}>{t.leave_one_family_out.map((x) => <Cell key={x.held_out_family} fill={x.R2 < 0 ? c.bad : x.R2 < 0.5 ? c.estimate : c.good} />)}</Bar></BarChart></ResponsiveContainer></div>
              <p className="text-xs text-muted">Red: worse than guessing · orange: weak · green: R² ≥ 0.5. Colour is backed by the value in the tooltip and table below.</p>
            </Card>
          </div>
          <Card title="Held-out family detail"><div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className="th">Held-out family</th><th className="th">Test records</th><th className="th">R²</th><th className="th">MAE ({t.unit})</th><th className="th">Reading</th></tr></thead><tbody>{t.leave_one_family_out.map((x) => { const r = r2Reading(x.R2); return <tr key={x.held_out_family}><td className="td">{x.held_out_family}</td><td className="td">{x.n_test}</td><td className="td">{x.R2.toFixed(3)}</td><td className="td">{fmt(x.MAE)}</td><td className="td"><Badge tone={r.tone}>{r.text}</Badge></td></tr>; })}</tbody></table></div></Card>
          <Card title="All models compared (grouped 5-fold CV)" subtitle="Every candidate, same folds, untuned."><div className="overflow-x-auto"><table className="w-full text-sm" data-testid="all-models"><thead><tr><th className="th">Model</th><th className="th">CV R² (mean ± sd)</th><th className="th">CV MAE ({t.unit})</th><th className="th">Hold-out R²</th></tr></thead><tbody>{(t.all_models ?? [t.best]).map((m) => <tr key={m.model} className={m.model === t.best_model ? "bg-surface2 font-semibold" : ""}><td className="td">{m.model}{m.model === t.best_model && " ★"}</td><td className="td">{fixed(m.cv_grouped.R2_mean)} ± {fixed(m.cv_grouped.R2_sd)}</td><td className="td">{fmt(m.cv_grouped.MAE_mean)}</td><td className="td">{fixed(m.holdout.R2)}</td></tr>)}</tbody></table></div></Card>
          {t.limitations.length > 0 && <Callout tone="warn" title="Limitations for this task"><ul className="list-disc space-y-1 pl-5">{t.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul></Callout>}
          {task && <ResponseCurve families={props.data?.families ?? []} />}
          <Callout title="Global limitations">{perf.data!.limitations.join(" ")}</Callout>
        </div>)}
    </div>
  );
}
