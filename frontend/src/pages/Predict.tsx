import { useEffect, useMemo, useState } from "react";
import { useAsync } from "../hooks/useAsync";
import { useHealth } from "../context/HealthContext";
import { cached } from "../api/cache";
import { getProperties, postPredict } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { PredictResponse, PredictionTaskInfo } from "../api/types";
import { Badge, Callout, Card, Disclosures, ErrorState, EstimateBadge, Field, Loading, PageHeader, Spinner } from "../components/ui";
import { fixed, fmt } from "../lib/format";

const TASK_TITLES: Record<string, string> = { Sy_from_Su: "Yield strength from ultimate strength", Su_from_Sy: "Ultimate strength from yield strength", A5_from_Su_Sy: "Elongation from Su and Sy", Bhn_from_Su: "Brinell hardness from Su", Su_context_only: "Typical Su from material context", Sy_context_only: "Typical Sy from material context" };

export function ResultCard({ r }: { r: PredictResponse }) {
  const lofo = r.family_generalisation.leave_one_family_out_for_requested_family; const te = r.typical_error;
  return (
    <div data-testid="prediction-result" className="rounded-xl border-2 border-dashed border-estimate/60 bg-estimate/5 p-4">
      <div className="flex flex-wrap items-center gap-2"><EstimateBadge label={r.result_label} /><Badge>Not a measurement</Badge></div>
      <div className="mt-3 text-sm text-muted">{r.target} — {r.model_kind}</div>
      <div className="text-4xl font-bold text-estimate" data-testid="predicted-value">≈ {fmt(r.predicted_value)} <span className="text-lg font-medium">{r.unit}</span></div>
      <p className="mt-1 text-sm">Typical error on held-out data: about <b>±{fmt(te.holdout_mae ?? te.cv_grouped_mae)} {te.unit}</b> (mean absolute error). <span className="text-muted">{te.note}</span></p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3 text-sm">
        <div className="rounded-lg bg-surface p-3"><div className="label">Model</div>{r.model_name}<div className="text-xs text-muted">trained on {r.model_metrics.n_train_rows} rows</div></div>
        <div className="rounded-lg bg-surface p-3"><div className="label">Grouped CV R²</div>{fixed(r.model_metrics.cv_grouped?.R2_mean)}<div className="text-xs text-muted">mean baseline {fixed(r.model_metrics.baseline_mean_cv_r2)}</div></div>
        <div className="rounded-lg bg-surface p-3"><div className="label">Family transfer (LOFO)</div>{lofo ? `R² ${fixed(lofo.r2)}` : "not available"}<div className="text-xs text-muted">{lofo ? `${lofo.n_test} test records` : "family not held out"}</div></div>
      </div>
      {lofo && <p className="mt-2 text-sm"><b>Cross-family check:</b> {lofo.interpretation}</p>}
      <p className="mt-2 text-xs text-muted">{r.family_generalisation.note}</p>
      {Object.keys(r.defaulted_inputs).length > 0 && <Callout tone="warn" title="Defaulted inputs"><ul className="list-disc pl-5">{Object.entries(r.defaulted_inputs).map(([k, v]) => <li key={k}>{k} = {fmt(v.value)} {v.unit} — {v.source}</li>)}</ul></Callout>}
      {r.warnings.length > 0 && <div className="mt-3" data-testid="prediction-warnings"><Callout tone="warn" title="Warnings"><ul className="list-disc space-y-1 pl-5">{r.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul></Callout></div>}
      <p className="mt-3 text-xs text-muted">No prediction interval is provided: the error above is an average over a hold-out set, not a bound for this material.</p>
    </div>
  );
}

export default function Predict() {
  const { state, modelLoaded } = useHealth();
  const props = useAsync((s) => cached("properties", () => getProperties(s)), [], state !== "offline");
  const tasks = props.data?.prediction_tasks ?? [];
  const [taskId, setTaskId] = useState(""); const [vals, setVals] = useState<Record<string, string>>({}); const [family, setFamily] = useState(""); const [ht, setHt] = useState(""); const [allowDef, setAllowDef] = useState(false);
  const [res, setRes] = useState<PredictResponse | null>(null); const [err, setErr] = useState<ApiError | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (!taskId && tasks.length) setTaskId(tasks[0].task); }, [tasks, taskId]);
  const task: PredictionTaskInfo | undefined = tasks.find((t) => t.task === taskId);
  useEffect(() => { setVals({}); setRes(null); setErr(null); if (task) { setFamily(task.categorical_inputs.Family[0] ?? ""); setHt(task.categorical_inputs.HT_class[0] ?? ""); } }, [taskId]); // eslint-disable-line
  const loaded = modelLoaded(taskId);
  const problems = useMemo(() => {
    if (!task) return {} as Record<string, string>; const p: Record<string, string> = {};
    for (const [k, spec] of Object.entries(task.numeric_inputs)) {
      const raw = vals[k]; if (raw === undefined || raw.trim() === "") { if (!(allowDef && !spec.required && spec.default_if_omitted)) p[k] = spec.required ? "Required" : "Enter a value, or tick “Allow family defaults” below"; continue; }
      const n = Number(raw); if (!Number.isFinite(n)) p[k] = "Enter a number"; else if (n <= 0) p[k] = "Must be greater than 0";
    }
    return p;
  }, [task, vals, allowDef]);
  const outOfRange = (k: string) => { const spec = task?.numeric_inputs[k]; const n = Number(vals[k]); return !!spec && vals[k]?.trim() && Number.isFinite(n) && (n < spec.training_min || n > spec.training_max); };

  async function submit(e: React.FormEvent) {
    e.preventDefault(); if (!task || Object.keys(problems).length) return; setBusy(true); setErr(null); setRes(null);
    const inputs: Record<string, number> = {}; for (const [k, v] of Object.entries(vals)) if (v.trim() !== "" && task.numeric_inputs[k]) inputs[k] = Number(v);
    try { setRes(await postPredict({ task: task.task, inputs, family, heat_treatment_class: ht, allow_family_defaults: allowDef }));} catch (x) { setErr(x instanceof ApiError ? x : new ApiError("network", String(x))); } finally { setBusy(false); }
  }
  if (state === "offline") return <><PageHeader title="Prediction Studio" /><ErrorState error={new Error("The API is offline. Start it with .\\run_api.ps1 and press Recheck.")} title="Predictions need the API" /></>;
  const ctxOnly = task?.kind.includes("context") || task?.task.endsWith("context_only");

  return (
    <div>
      <PageHeader title="Prediction Studio" subtitle="Estimate a missing property from properties you know. Results are model estimates learned from the handbook dataset — never measurements, and not a substitute for testing or the governing standard." />
      {props.loading ? <Loading /> : props.error ? <ErrorState error={props.error} onRetry={props.reload} /> : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,26rem)_1fr]">
          <Card title="Inputs" subtitle="The target property is never an input to its own prediction.">
            <form onSubmit={submit} className="space-y-3" data-testid="predict-form" noValidate>
              <Field label="What do you want to estimate?"><select className="select" aria-label="Prediction task" value={taskId} onChange={(e) => setTaskId(e.target.value)}>{tasks.map((t) => <option key={t.task} value={t.task}>{TASK_TITLES[t.task] ?? t.task}{modelLoaded(t.task) ? "" : " (model unavailable)"}</option>)}</select></Field>
              {task && <div className="flex flex-wrap gap-2 text-xs"><Badge tone="estimate">{task.result_label}</Badge><Badge>{task.model}</Badge><Badge>{task.training_rows} training rows</Badge></div>}
              {ctxOnly && <Callout tone="warn" title="Typical Property Estimate">This uses only family / heat-treatment context. It gives a typical value for that kind of material, not a value for a specific alloy.</Callout>}
              {task && Object.entries(task.numeric_inputs).map(([k, spec]) => (
                <Field key={k} label={`${k} (${spec.unit === "-" ? "unitless" : spec.unit})${spec.required ? "" : " — optional with default"}`} hint={<>Training range {fmt(spec.training_min)}–{fmt(spec.training_max)}{spec.unit && spec.unit !== "-" ? " " + spec.unit : ""}{spec.default_if_omitted ? ` · if blank: ${spec.default_if_omitted}` : ""}{task.high_dependence_inputs.includes(k) ? " · strongly drives the result" : ""}</>}>
                  <input className={`input ${problems[k] ? "border-bad" : ""}`} inputMode="decimal" aria-label={k} value={vals[k] ?? ""} onChange={(e) => setVals((v) => ({ ...v, [k]: e.target.value }))} />
                  {problems[k] && <span className="text-xs text-bad">{problems[k]}</span>}{outOfRange(k) && !problems[k] && <span className="block text-xs text-warn">Outside the training range — extrapolation, low confidence.</span>}
                </Field>))}
              {task && <div className="grid grid-cols-2 gap-2"><Field label="Family"><select className="select" aria-label="Family" value={family} onChange={(e) => setFamily(e.target.value)}>{task.categorical_inputs.Family.map((f) => <option key={f}>{f}</option>)}</select></Field>
                <Field label="Heat treatment"><select className="select" aria-label="Heat treatment" value={ht} onChange={(e) => setHt(e.target.value)}>{task.categorical_inputs.HT_class.map((f) => <option key={f}>{f}</option>)}</select></Field></div>}
              {task && Object.values(task.numeric_inputs).some((s) => s.default_if_omitted) && <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-1" checked={allowDef} onChange={(e) => setAllowDef(e.target.checked)} />Allow family defaults for blank optional inputs (they will be listed in the result)</label>}
              {!loaded && task && <Callout tone="bad" title="Model not loaded">The API reports this model as unavailable, so it cannot predict right now.</Callout>}
              <button className="btn btn-primary w-full" type="submit" disabled={busy || !loaded || Object.keys(problems).length > 0}>{busy ? <><Spinner className="h-4 w-4" />Predicting…</> : "Estimate property"}</button>
            </form>
          </Card>
          <div className="space-y-4">
            {err && <ErrorState error={err} title="The API rejected this request" />}
            {res ? <ResultCard r={res} /> : !err && <Card><p className="text-sm text-muted">Enter the inputs and press <b>Estimate property</b>. The result card will appear here, with its typical error and cross-family reliability.</p></Card>}
            {task && <Card title="Input requirements for this task" subtitle="Straight from the API."><ul className="list-disc space-y-1 pl-5 text-sm text-muted"><li>Target: {task.target} ({task.target_unit}) — never an input.</li>{Object.entries(task.numeric_inputs).map(([k, s]) => <li key={k}>{k}: {s.required ? "required" : "optional"}, trained on {fmt(s.training_min)}–{fmt(s.training_max)} {s.unit}</li>)}<li>Families seen in training: {task.categorical_inputs.Family.join(", ")}</li></ul></Card>}
            <Disclosures items={props.data?.disclosures ?? []} title="Dataset disclosures" />
          </div>
        </div>)}
    </div>
  );
}
