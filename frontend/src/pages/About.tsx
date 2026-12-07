import { useAsync } from "../hooks/useAsync";
import { useHealth } from "../context/HealthContext";
import { cached } from "../api/cache";
import { getProperties } from "../api/endpoints";
import { API_BASE_URL } from "../api/client";
import { Badge, Card, Disclosures, PageHeader } from "../components/ui";

export default function About() {
  const { health, state } = useHealth();
  const props = useAsync((s) => cached("properties", () => getProperties(s)), [], state !== "offline");
  return (
    <div>
      <PageHeader title="About MechMat Nexus" subtitle="An engineering material-intelligence prototype: explore a handbook dataset, estimate missing properties with machine learning, and rank materials against your requirements." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="What it does">
          <ul className="list-disc space-y-1 pl-5 text-sm"><li><b>Explore</b> dataset values with search, filters and charts.</li><li><b>Predict</b> a missing property (e.g. yield from ultimate strength) — clearly labelled as a model estimate.</li><li><b>Recommend</b> materials: hard constraints first, then TOPSIS ranking by weighted criteria, with sensitivity analysis.</li><li><b>Compare</b> materials side by side.</li><li><b>Explain</b> how reliable each model is, including its weak spots.</li></ul>
        </Card>
        <Card title="Live system status" subtitle="Read from the API right now">
          <dl className="grid grid-cols-2 gap-y-2 text-sm"><dt className="text-muted">API address</dt><dd className="break-all">{API_BASE_URL}</dd><dt className="text-muted">Status</dt><dd data-testid="about-status">{state}</dd><dt className="text-muted">API version</dt><dd>{health?.api_version ?? "—"}</dd><dt className="text-muted">scikit-learn installed</dt><dd>{health?.sklearn_runtime_version ?? "—"}</dd>
            <dt className="text-muted">Dataset</dt><dd>{health ? (health.dataset.loaded ? "loaded" : "not loaded") : "—"}</dd><dt className="text-muted">Models loaded</dt><dd>{health ? `${Object.values(health.models).filter((m) => m.loaded).length} / ${Object.keys(health.models).length}` : "—"}</dd></dl>
          {health?.warnings.map((w, i) => <p key={i} className="mt-2 rounded-lg border border-warn/40 bg-warn/10 p-2 text-xs">{w}</p>)}
        </Card>
        <Card title="Data and its limits">
          <ul className="list-disc space-y-1 pl-5 text-sm text-muted"><li>One supplied handbook-style table (1,552 records, 1,299 unique materials). There is no composition, process, temperature, fatigue, thermal, cost or sustainability data, so none is shown or predicted.</li><li>Units are provisional: MPa, kg/m³, %, HB, HV.</li><li>Whether Su/Sy are minimum or typical values is not stated in the data.</li><li>The <code>pH</code> column is undocumented and excluded.</li><li>Material families and heat-treatment classes are derived by the project from names, not supplied.</li><li>Dataset rows are never deleted; suspicious values are flagged and treated as missing.</li></ul>
        </Card>
        <Card title="How to read the labels">
          <div className="space-y-2 text-sm"><div className="flex items-center gap-2"><Badge tone="dataset">Dataset value</Badge>stored in the handbook table.</div><div className="flex items-center gap-2"><Badge tone="estimate">Model estimate</Badge>produced by a model; not a measurement; shown in an orange dashed box.</div><div className="flex items-center gap-2"><Badge>no dataset value</Badge>the dataset is empty here; it is never treated as 0.</div></div>
          <p className="mt-3 text-xs text-muted">Models are untuned scikit-learn regressors checked with grouped cross-validation and leave-one-family-out tests. Transfer to unseen families is weak for several targets.</p>
        </Card>
        <Card title="Technology" className="lg:col-span-2"><div className="flex flex-wrap gap-2 text-sm">{["Python", "FastAPI", "Pydantic", "pandas", "scikit-learn", "joblib", "React", "TypeScript", "Tailwind CSS", "Recharts", "Vite"].map((t) => <Badge key={t}>{t}</Badge>)}</div>
          <p className="mt-3 text-xs text-muted">{props.data ? `${props.data.properties.length} properties · ${props.data.prediction_tasks.length} prediction tasks · ${props.data.families.length} families · ${props.data.standards.length} standards, all read from the API.` : "Loading counts from the API…"}</p></Card>
      </div>
      <div className="mt-4"><Disclosures items={props.data?.disclosures ?? []} title="Dataset disclosures" /></div>
    </div>
  );
}
