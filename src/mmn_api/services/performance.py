from .common import ApiError, clean_nan
from .predict import task_requirements, result_label

GENERAL_LIMITS = [
    "Evaluation uses grouped cross-validation, a group-aware hold-out split and leave-one-family-out tests on the same handbook dataset. This is NOT external validation.",
    "No chemical composition or process parameters exist in the dataset; models relate known properties and material context to an unknown property.",
    "Su/Sy minimum-vs-typical status is unknown; units are provisional.",
    "Strong in-family scores mostly reflect well-known relationships between related properties (e.g. strength vs hardness).",
    "Models were not tuned; no prediction intervals are provided.",
]
KIND_LIMITS = {
    "property-to-property": ["The main input is itself a strongly correlated mechanical property, so this is a conversion between related properties, not new information."],
    "context-only (no strength input)": ["Typical Property Estimate: only family, condition and general constants are used; expect large errors for individual grades."],
}

def model_performance(state, task=None, include_all_models=False):
    if state.metrics_error or not state.metrics: raise ApiError(503, f"Evaluation metrics are not available: {state.metrics_error or 'not loaded'}")
    if task is not None and task not in state.registry: raise ApiError(404, f"Unknown task '{task}'. Available: {sorted(state.registry)}")
    m = state.metrics; tasks = []
    for t, r in state.registry.items():
        if task and t != task: continue
        best = r["model"]; cv = m["cv"][m["cv"].task == t]; ho = m["holdout"][m["holdout"].task == t]; lo = m["lofo"][m["lofo"].task == t]
        def row(model):
            c = cv[cv.model == model].iloc[0]; h = ho[ho.model == model].iloc[0]
            return dict(model=model, cv_grouped={k: c[k] for k in ("R2_mean","R2_sd","MAE_mean","MAE_sd","RMSE_mean","RMSE_sd")}, n_train_rows=int(c["n_train"]),
                        holdout={"R2": h["R2"], "MAE": h["MAE"], "RMSE": h["RMSE"], "n_test": int(h["n_test"])})
        entry = dict(task=t, target=r["target"], unit=r["target_unit"], kind=r["kind"], result_label=result_label(r["kind"]), best_model=best, selection_rule="lowest mean grouped-CV RMSE (baseline excluded)",
                     best=row(best), baseline=row("Baseline (mean)"), n_rows_used=r["n_rows_used"],
                     leave_one_family_out=[dict(held_out_family=x.held_out_family, n_test=int(x.n_test), R2=x.R2, MAE=x.MAE, RMSE=x.RMSE) for x in lo[lo.model == best].itertuples()],
                     shuffled_target_check_r2=float(m["shuffled"].set_index("task").loc[t, "R2_holdout_shuffled_target"]),
                     permutation_importance=[dict(feature=x.feature, rmse_increase_mean=x.rmse_increase_mean, rmse_increase_sd=x.rmse_increase_sd) for x in m["importance"][m["importance"].task == t].sort_values("rmse_increase_mean", ascending=False).itertuples()],
                     input_requirements=task_requirements(state, t), high_dependence_inputs=r["high_dependence_inputs"], limitations=KIND_LIMITS.get(r["kind"], []))
        if include_all_models:
            entry["all_models"] = [row(mn) for mn in cv.model]
            entry["leave_one_family_out_all_models"] = [dict(model=x.model, held_out_family=x.held_out_family, n_test=int(x.n_test), R2=x.R2, MAE=x.MAE, RMSE=x.RMSE) for x in lo.itertuples()]
        tasks.append(entry)
    method = dict(hold_out="20% of validation groups, never used for model selection", cv="grouped 5-fold on the remaining 80%", leave_one_family_out="train on all other families, test on the unseen family",
                  validation_groups="rows with identical numeric signature or the same material name are kept together", seed=42, tuning="none",
                  note="Metrics were computed before the final refit on all rows; they are read from reports/*.csv produced by scripts/03_train_models.py.")
    return clean_nan(dict(tasks=tasks, method=method, limitations=GENERAL_LIMITS, source_files=["reports/metrics_cv_grouped.csv","reports/metrics_holdout.csv","reports/metrics_leave_one_family_out.csv","reports/shuffled_target_check.csv","reports/permutation_importance.csv","models/model_registry.json"]))
