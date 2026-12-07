import math
import pandas as pd
from mmn.labels import TYPICAL_ESTIMATE_LABEL, CRITERIA
from .common import ApiError, clean_nan

CONTEXT_NUM = ("E", "Ro", "mu")
PHYSICAL_LIMITS = {"E": (1e3, 1e7), "Ro": (100, 30000), "mu": (0.0, 0.5)}      # sanity bounds for accepted input, not training range
MEASUREMENT_STATEMENT = "Model estimate learned from handbook data. It is NOT an experimental measurement."

def result_label(kind): return TYPICAL_ESTIMATE_LABEL if kind.startswith("context-only") else "Model estimate (property-to-property relationship)"

def _r(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)

def task_requirements(state, task):
    r = state.registry[task]; primary = [k for k in r["numeric_inputs"] if k not in CONTEXT_NUM]
    num = {k: dict(unit=v["unit"], training_min=v["min"], training_max=v["max"], required=k in primary,
                   default_if_omitted=None if k in primary else "median of the chosen family in the dataset (reported in defaulted_inputs)") for k, v in r["numeric_inputs"].items()}
    return dict(task=task, target=r["target"], target_unit=r["target_unit"], kind=r["kind"], result_label=result_label(r["kind"]), model=r["model"], training_rows=r["n_rows_used"],
                numeric_inputs=num, categorical_inputs=r["categorical_inputs"], target_is_never_an_input=True, high_dependence_inputs=r["high_dependence_inputs"])

def _metrics(state, task, model):
    m = state.metrics; out = dict(cv_grouped=None, holdout=None, baseline_mean_cv_r2=None, n_train_rows=state.registry[task]["n_rows_used"])
    if m:
        cv = m["cv"]; cv = cv[cv.task == task]; b = cv[cv.model == model]; base = cv[cv.model == "Baseline (mean)"]
        h = m["holdout"]; h = h[(h.task == task) & (h.model == model)]
        if len(b): out["cv_grouped"] = {k: _r(b.iloc[0][k]) for k in ("R2_mean","R2_sd","MAE_mean","MAE_sd","RMSE_mean","RMSE_sd")}
        if len(h): out["holdout"] = {k: _r(h.iloc[0][k]) for k in ("R2","MAE","RMSE","n_test")}
        if len(base): out["baseline_mean_cv_r2"] = _r(base.iloc[0]["R2_mean"])
    return out

def _interpret(r2):
    if r2 is None: return "no leave-one-family-out result available"
    if r2 < 0: return "worse than simply predicting the mean of that family"
    if r2 < 0.3: return "low reliability"
    if r2 < 0.7: return "moderate reliability"
    return "good reliability"

def predict(state, req):
    if not state.registry: raise ApiError(503, f"Model registry is not loaded: {state.model_errors.get('_registry', 'unknown error')}")
    if req.task not in state.registry:
        raise ApiError(422, f"Unsupported task '{req.task}'. Supported: {sorted(state.registry)}")
    if req.task not in state.models:
        raise ApiError(503, f"Model for '{req.task}' is not loaded: {state.model_errors.get(req.task, 'unknown error')}")
    if not state.data_ok: raise ApiError(503, "Dataset is not loaded; see /api/health")
    reg = state.registry[req.task]; target = reg["target"]; allowed = reg["numeric_inputs"]; primary = [k for k in allowed if k not in CONTEXT_NUM]
    # ---- input validation ----
    if target in req.inputs: raise ApiError(422, f"'{target}' is the target of task '{req.task}' and can never be used as an input.")
    unknown = [k for k in req.inputs if k not in allowed]
    if unknown: raise ApiError(422, f"Input(s) {unknown} are not accepted by task '{req.task}'. Accepted numeric inputs: {list(allowed)}")
    missing_primary = [k for k in primary if k not in req.inputs]
    if missing_primary: raise ApiError(422, f"Missing required input(s) for task '{req.task}': {missing_primary}")
    for k, v in req.inputs.items():
        lo, hi = PHYSICAL_LIMITS.get(k, (0.0, 1e6))
        if not (lo < v <= hi): raise ApiError(422, f"Input '{k}'={v} is outside the physically sensible range ({lo}, {hi}] for {allowed[k]['unit']}.")
    fams = reg["categorical_inputs"]["Family"]
    if req.family not in fams:
        extra = " (this task has no training data for other families)" if len(fams) < 5 else ""
        raise ApiError(422, f"Family '{req.family}' is not supported by task '{req.task}'. Supported: {fams}{extra}")
    if req.heat_treatment_class not in reg["categorical_inputs"]["HT_class"]:
        raise ApiError(422, f"heat_treatment_class '{req.heat_treatment_class}' is not supported. Supported: {reg['categorical_inputs']['HT_class']}")
    defaulted = {}; used = dict(req.inputs)
    for k in [c for c in allowed if c in CONTEXT_NUM and c not in req.inputs]:
        if not req.allow_family_defaults: raise ApiError(422, f"Input '{k}' is required when allow_family_defaults is false.")
        used[k] = state.family_defaults[req.family][k]; defaulted[k] = dict(value=used[k], unit=allowed[k]["unit"], source=f"median of '{req.family}' records in the dataset")
    if req.heat_treatment_class == "unspecified": defaulted_ht = True
    else: defaulted_ht = False
    row = {k: used[k] for k in allowed}; row.update(Family=req.family, HT_class=req.heat_treatment_class)
    X = pd.DataFrame([row])
    assert target not in X.columns
    pred = float(state.models[req.task].predict(X)[0])
    if not math.isfinite(pred): raise ApiError(500, "Model returned a non-finite value")
    # ---- warnings ----
    w = [MEASUREMENT_STATEMENT]
    if reg["kind"].startswith("context-only"): w.append(f"{TYPICAL_ESTIMATE_LABEL}: derived only from material family, heat-treatment class and general constants, with no strength input. It is a typical value for that class, not a prediction for a specific grade.")
    for k, v in req.inputs.items():
        a = allowed[k]
        if v < a["min"] or v > a["max"]: w.append(f"Extrapolation: {k}={v:g} {a['unit']} is outside the training range {a['min']:g}-{a['max']:g}; the estimate is unreliable.")
    if defaulted: w.append(f"Defaulted inputs (family medians, not user data): {', '.join(defaulted)}.")
    if defaulted_ht: w.append("heat_treatment_class is 'unspecified'; the model treats this as an unknown condition (48% of training rows were unspecified).")
    if target == "Sy" and "Su" in used and pred > used["Su"]: w.append("Predicted yield strength exceeds the supplied Su, which is physically unusual; check the inputs.")
    if target == "Su" and "Sy" in used and pred < used["Sy"]: w.append("Predicted tensile strength is below the supplied Sy, which is physically unusual; check the inputs.")
    n_fam = state.family_counts.get(req.task, {}).get(req.family)
    if n_fam is not None and n_fam < 60: w.append(f"Only {n_fam} training records exist for '{req.family}' in this task; treat the estimate with extra caution.")
    # ---- generalisation to other families (from the real leave-one-family-out results) ----
    metrics = _metrics(state, req.task, reg["model"]); lofo = None
    if state.metrics:
        L = state.metrics["lofo"]; L = L[(L.task == req.task) & (L.model == reg["model"]) & (L.held_out_family == req.family)]
        if len(L): lofo = dict(r2=_r(L.iloc[0]["R2"]), mae=_r(L.iloc[0]["MAE"]), rmse=_r(L.iloc[0]["RMSE"]), n_test=int(L.iloc[0]["n_test"]), interpretation=_interpret(_r(L.iloc[0]["R2"])))
    gen = dict(families_in_training=fams, requested_family_training_records=n_fam, leave_one_family_out_for_requested_family=lofo,
               note="The saved model was trained on all listed families. The leave-one-family-out figures show how this kind of model performs on a family it has NOT seen; use them as a guide to reliability for any material class outside the training families.")
    w.append("Validity is limited to the material families listed in family_generalisation.families_in_training. For other materials (polymers, ceramics, other alloy classes) no validation exists, and cross-family tests in this project show weak transfer for some targets.")
    if lofo and (lofo["r2"] is None or lofo["r2"] < 0.3): w.append(f"Cross-family validation for '{req.family}' was weak for this task (R²={lofo['r2']:.2f} when the family was held out): {lofo['interpretation']}.")
    ho = metrics["holdout"]; cv = metrics["cv_grouped"]
    typical = dict(holdout_mae=ho and ho["MAE"], cv_grouped_mae=cv and cv["MAE_mean"], unit=reg["target_unit"],
                   note="Typical absolute error on held-out records of the same dataset. It is not a prediction interval for this input.")
    out = dict(task=req.task, target=target, unit=reg["target_unit"], predicted_value=pred, result_label=result_label(reg["kind"]), data_origin="machine-learning model estimate",
               model_name=reg["model"], model_kind=reg["kind"], typical_error=typical, model_metrics=metrics, inputs_used=dict(numeric=used, family=req.family, heat_treatment_class=req.heat_treatment_class),
               defaulted_inputs=defaulted, input_requirements=task_requirements(state, req.task), warnings=w, family_generalisation=gen)
    return clean_nan(out)
