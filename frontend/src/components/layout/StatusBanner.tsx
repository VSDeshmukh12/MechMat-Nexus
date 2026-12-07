import { useHealth } from "../../context/HealthContext";
import { Icon } from "../ui";

/** Always-visible service status. Surfaces the API's own warnings verbatim (incl. the scikit-learn version mismatch). */
export function StatusBanner() {
  const { health, state, error, refresh } = useHealth();
  if (state === "loading" || state === "ok") return null;
  const bad = state !== "degraded";
  // M6: explain the real cause of "degraded" (missing model vs scikit-learn version mismatch) instead of always blaming the version.
  const missingModels = Object.entries(health?.models ?? {}).filter(([, m]) => !m.loaded).map(([k]) => k);
  const versionMismatch = (health?.warnings ?? []).some((w) => /scikit-learn/i.test(w));
  const title = state === "offline" ? "API not reachable" : state === "unavailable" ? "Dataset unavailable — API is up but cannot serve data" : "Degraded: results may differ from the validated ones";
  return (
    <div role="alert" data-testid="status-banner" data-state={state} className={`border-b px-4 py-2.5 text-sm ${bad ? "border-bad/40 bg-bad/10" : "border-warn/40 bg-warn/10"}`}>
      <div className="mx-auto flex max-w-7xl flex-wrap items-start gap-2">
        <Icon name="warn" className={`mt-0.5 h-4 w-4 shrink-0 ${bad ? "text-bad" : "text-warn"}`} />
        <div className="min-w-0 flex-1">
          <div className={`font-semibold ${bad ? "text-bad" : "text-warn"}`}>{title}</div>
          {state === "offline" && <p className="text-ink">{error?.message}</p>}
          {health?.warnings.map((w, i) => <p key={i} className="text-ink">{w}</p>)}
          {state === "degraded" && missingModels.length > 0 && <p className="text-muted" data-testid="banner-missing-models">Models not loaded: {missingModels.join(", ")}. Predictions for those tasks are unavailable; the other tasks still run. Fix: run run_all.ps1 to retrain the models.</p>}
          {state === "degraded" && health && !health.model_metrics.loaded && <p className="text-muted">The model evaluation metrics could not be loaded, so accuracy figures are unavailable.</p>}
          {state === "degraded" && versionMismatch && <p className="text-muted">Installed scikit-learn: {health?.sklearn_runtime_version}. Predictions still run, but are not guaranteed to match the validated results. Fix: reinstall the pinned versions in requirements.txt or retrain with run_all.ps1.</p>}
        </div>
        <button className="btn btn-sm" onClick={refresh}>Recheck</button>
      </div>
    </div>
  );
}
