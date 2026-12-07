"""TOPSIS material recommendation engine (framework-free; returns JSON-serialisable dicts).

Pipeline:  alternatives -> family filter -> MANDATORY constraints (hard filter) -> complete-case check on ranking criteria
           -> TOPSIS on the survivors -> explanations -> optional weight-sensitivity.
Nothing is ever imputed: a missing value cannot satisfy a constraint and a candidate missing a ranking criterion is not ranked."""
from __future__ import annotations
import math
from dataclasses import dataclass, field
import numpy as np, pandas as pd
from .labels import CRITERIA, DATA_DISCLOSURES, PROPERTY_ORDER
from .topsis import normalize_weights, normalize_matrix, closeness_from_normalized, competition_ranks
from .sensitivity import run_sensitivity

class RequestError(ValueError):
    """Invalid user request (an API layer should map this to HTTP 422)."""

@dataclass
class Constraint:
    property: str
    min: float | None = None
    max: float | None = None

@dataclass
class Criterion:
    property: str
    weight: float = 1.0
    direction: str | None = None        # None = default from labels.CRITERIA

@dataclass
class RecommendationRequest:
    criteria: list
    constraints: list = field(default_factory=list)
    families: list | None = None
    top_n: int | None = 10
    sensitivity: bool = True
    sensitivity_samples: int = 1000
    sensitivity_seed: int = 42
    include_excluded: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "RecommendationRequest":
        if not isinstance(d, dict): raise RequestError("request must be an object")
        def num(v, what):
            if v is None: return None
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): raise RequestError(f"{what} must be a finite number")
            return float(v)
        crit = [Criterion(c["property"], num(c.get("weight", 1.0), "weight"), c.get("direction")) for c in d.get("criteria", [])]
        cons = [Constraint(c["property"], num(c.get("min"), "min"), num(c.get("max"), "max")) for c in d.get("constraints", [])]
        return cls(criteria=crit, constraints=cons, families=d.get("families"), top_n=d.get("top_n", 10),
                   sensitivity=bool(d.get("sensitivity", True)), sensitivity_samples=int(d.get("sensitivity_samples", 1000)),
                   sensitivity_seed=int(d.get("sensitivity_seed", 42)), include_excluded=bool(d.get("include_excluded", False)))

def _fmt(v, p):
    if v is None or (isinstance(v, float) and math.isnan(v)): return "n/a"
    return f"{v:,.4g} {CRITERIA[p]['unit']}"
def _clean(o):
    if isinstance(o, dict): return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_clean(v) for v in o]
    if isinstance(o, (np.floating, float)): return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, np.integer): return int(o)
    if isinstance(o, np.bool_): return bool(o)
    return o

def validate_request(req: RecommendationRequest, alts: pd.DataFrame):
    if not req.criteria: raise RequestError("select at least one ranking criterion")
    seen = set()
    for c in req.criteria:
        if c.property not in CRITERIA: raise RequestError(f"unknown criterion '{c.property}'. Valid: {PROPERTY_ORDER}")
        if c.property in seen: raise RequestError(f"criterion '{c.property}' given twice")
        seen.add(c.property)
        if c.direction not in (None, "benefit", "cost"): raise RequestError("direction must be 'benefit' or 'cost'")
        if c.weight is None or not math.isfinite(c.weight) or c.weight < 0: raise RequestError(f"weight for '{c.property}' must be a number >= 0")
    if sum(c.weight for c in req.criteria) <= 0: raise RequestError("at least one criterion weight must be > 0")
    seen = set()
    for k in req.constraints:
        if k.property not in CRITERIA: raise RequestError(f"unknown constraint property '{k.property}'. Valid: {PROPERTY_ORDER}")
        if k.property in seen: raise RequestError(f"more than one constraint for '{k.property}' (use min and max in one constraint)")
        seen.add(k.property)
        if k.min is None and k.max is None: raise RequestError(f"constraint on '{k.property}' needs a min and/or max")
        if k.min is not None and k.max is not None and k.min > k.max: raise RequestError(f"constraint on '{k.property}': min is greater than max")
    if req.families is not None:
        known = set(alts["family"])
        bad = [f for f in req.families if f not in known]
        if bad: raise RequestError(f"unknown family {bad}. Available: {sorted(known)}")
    if req.top_n is not None and (not isinstance(req.top_n, int) or req.top_n < 1): raise RequestError("top_n must be a positive integer or null")
    if req.sensitivity_samples < 10 or req.sensitivity_samples > 20000: raise RequestError("sensitivity_samples must be between 10 and 20000")

def _check_constraints(row, constraints):
    """-> (violations, missing, satisfied_details)"""
    viol, miss, ok = [], [], []
    for k in constraints:
        v = row[k.property]; u = CRITERIA[k.property]["unit"]
        if pd.isna(v): miss.append(f"{k.property} is not available in the dataset, so the requirement cannot be verified"); continue
        if k.min is not None and v < k.min: viol.append(f"{k.property} = {_fmt(v,k.property)} is below the required minimum {k.min:g} {u}")
        elif k.max is not None and v > k.max: viol.append(f"{k.property} = {_fmt(v,k.property)} is above the allowed maximum {k.max:g} {u}")
        else:
            if k.min is not None: ok.append(dict(property=k.property, requirement=f">= {k.min:g} {u}", actual=float(v), satisfied=True, margin_pct=(v-k.min)/abs(k.min)*100 if k.min else None))
            if k.max is not None: ok.append(dict(property=k.property, requirement=f"<= {k.max:g} {u}", actual=float(v), satisfied=True, margin_pct=(k.max-v)/abs(k.max)*100 if k.max else None))
    return viol, miss, ok

def recommend(alts: pd.DataFrame, req: RecommendationRequest | dict) -> dict:
    if isinstance(req, dict): req = RecommendationRequest.from_dict(req)
    validate_request(req, alts)
    A = alts.reset_index(drop=True)
    funnel = dict(records_in_dataset=int(A["n_records"].sum()), unique_alternatives=int(len(A)))
    # 1 family filter
    if req.families is not None:
        keep = A["family"].isin(req.families); funnel["excluded_by_family_filter"] = int((~keep).sum()); A = A[keep]
    else: funnel["excluded_by_family_filter"] = 0
    # 2 mandatory constraints (hard filter BEFORE ranking)
    passed, excluded, n_fail, n_miss = [], [], 0, 0
    for idx, row in A.iterrows():
        viol, miss, ok = _check_constraints(row, req.constraints)
        if viol or miss:
            if viol: n_fail += 1
            else: n_miss += 1
            excluded.append(dict(alt_id=row["alt_id"], name=row["name"], reasons=viol + miss, category="fails_constraint" if viol else "constraint_property_missing"))
        else: passed.append((idx, ok))
    funnel["failed_constraints"] = n_fail; funnel["excluded_only_because_property_missing"] = n_miss; funnel["passed_constraints"] = len(passed)
    P = A.loc[[i for i, _ in passed]]; ok_map = {A.loc[i, "alt_id"]: ok for i, ok in passed}
    # 3 complete-case on ranking criteria (never impute)
    props = [c.property for c in req.criteria]
    not_rankable = []
    mask = pd.Series(True, index=P.index)
    for p in props: mask &= P[p].notna()
    for _, row in P[~mask].iterrows():
        not_rankable.append(dict(alt_id=row["alt_id"], name=row["name"], missing_criteria=[p for p in props if pd.isna(row[p])]))
    Rk = P[mask]
    funnel["not_ranked_missing_criterion_values"] = int(len(not_rankable)); funnel["ranked"] = int(len(Rk))
    benefit = np.array([(c.direction or CRITERIA[c.property]["direction"]) == "benefit" for c in req.criteria])
    w = normalize_weights([c.weight for c in req.criteria])
    crit_out = [dict(property=c.property, label=CRITERIA[c.property]["label"], unit=CRITERIA[c.property]["unit"], derived=CRITERIA[c.property]["derived"],
                     type=("benefit (higher is better)" if b else "cost (lower is better)"), direction=("benefit" if b else "cost"),
                     direction_overridden=bool(c.direction and c.direction != CRITERIA[c.property]["direction"]),
                     weight_input=c.weight, weight_normalized=float(wi), candidates_with_value=int(P[c.property].notna().sum()), missing_among_candidates=int(P[c.property].isna().sum()))
                for c, b, wi in zip(req.criteria, benefit, w)]
    result = dict(request=dict(criteria=[c.__dict__ for c in req.criteria], constraints=[k.__dict__ for k in req.constraints], families=req.families, top_n=req.top_n),
                  funnel=funnel, criteria=crit_out, ranking=[], total_ranked=int(len(Rk)), not_rankable=not_rankable[:200], not_rankable_truncated=len(not_rankable) > 200,
                  disclosures=list(DATA_DISCLOSURES), method="TOPSIS (vector normalisation, Euclidean distance); see docs/TOPSIS_METHODOLOGY.md", messages=[])
    if req.include_excluded: result["excluded"] = excluded[:500]; result["excluded_truncated"] = len(excluded) > 500
    if len(Rk) == 0:
        result["messages"].append("No alternative passed all mandatory constraints and has values for every ranking criterion. Relax a constraint, remove a criterion that has missing data, or widen the family filter.")
        result["sensitivity"] = dict(available=False, reason="Nothing was ranked.")
        return _clean(result)
    X = Rk[props].to_numpy(float)
    R = normalize_matrix(X); c, sp, sm = closeness_from_normalized(R, w, benefit)
    ranks = competition_ranks(c)
    if len(Rk) == 1: result["messages"].append("Only one alternative qualified, so a TOPSIS score is not defined (n/a); it is listed as the sole candidate.")
    elif np.all(np.isnan(c)): result["messages"].append("All qualifying alternatives have identical values on the selected criteria, so TOPSIS scores are not defined (n/a) and all are tied.")
    # ranking order: rank, then closeness, then name (deterministic)
    order = sorted(range(len(Rk)), key=lambda i: (ranks[i], -(c[i] if not math.isnan(c[i]) else 0), Rk.iloc[i]["name"]))
    best = np.where(benefit, X.max(0), X.min(0)); worst = np.where(benefit, X.min(0), X.max(0))
    limit = len(order) if req.top_n is None else min(req.top_n, len(order))
    for pos in order[:limit]:
        row = Rk.iloc[pos]
        cs = []
        for j, cr in enumerate(req.criteria):
            span = abs(best[j] - worst[j]); position = None if span == 0 else float(abs(X[pos, j] - worst[j]) / span)
            cs.append(dict(property=cr.property, value=float(X[pos, j]), unit=CRITERIA[cr.property]["unit"], weight=float(w[j]), position_0_to_1=position, best_in_set=float(best[j]), worst_in_set=float(worst[j])))
        notes = []
        if row["n_records"] > 1: notes.append(f"Same property values appear under {row['n_records']} dataset listings; counted once (see also_listed_as).")
        if row["sy_was_spec_limit"]: notes.append("Yield strength is given only as a maximum specification limit in the source and is treated as not available.")
        if row["sy_gt_su"]: notes.append("The source lists Sy greater than Su for this entry; shown as published.")
        result["ranking"].append(dict(
            rank=int(ranks[pos]), alt_id=row["alt_id"], name=row["name"], also_listed_as=row["also_listed_as"], standards=row["standards"], family=row["family"],
            heat_treatment_classes=row["ht_classes"], n_dataset_records=int(row["n_records"]),
            topsis_score=None if math.isnan(c[pos]) else float(c[pos]), distance_to_ideal=float(sp[pos]), distance_to_worst=float(sm[pos]),
            properties={p: (None if pd.isna(row[p]) else float(row[p])) for p in PROPERTY_ORDER},
            constraints_satisfied=ok_map[row["alt_id"]], criterion_scores=cs, notes=notes,
            explanation=_explain(int(ranks[pos]), len(Rk), c[pos], ok_map[row["alt_id"]], cs, len(req.constraints)), data_source="dataset values (no predictions)"))
    result["sensitivity"] = (run_sensitivity(R, w, benefit, list(Rk["name"]), props, c, n_samples=req.sensitivity_samples, seed=req.sensitivity_seed)
                             if req.sensitivity else dict(available=False, reason="Not requested."))
    return _clean(result)

def _explain(rank, n, closeness, ok, cs, n_cons):
    head = f"Ranked #{rank} of {n} qualifying alternatives" + (f" with TOPSIS closeness {closeness:.3f} (1 = best possible, 0 = worst possible among these candidates)." if not math.isnan(closeness) else " (TOPSIS score n/a: no basis for comparison).")
    cons = (f" It meets all {n_cons} mandatory requirement(s): " + "; ".join(f"{k['property']} {_fmt(k['actual'], k['property'])} {k['requirement']}" for k in ok) + ".") if ok else " No mandatory constraints were set."
    strong = [x for x in sorted(cs, key=lambda x: -x["weight"]) if x["position_0_to_1"] is not None and x["position_0_to_1"] >= 0.75]
    weak = [x for x in sorted(cs, key=lambda x: -x["weight"]) if x["position_0_to_1"] is not None and x["position_0_to_1"] <= 0.25]
    s = ""
    if strong: s += " Strong on: " + ", ".join(f"{x['property']} ({x['value']:,.4g} {x['unit']})" for x in strong[:3]) + "."
    if weak: s += " Trade-off (weak among candidates): " + ", ".join(f"{x['property']} ({x['value']:,.4g} {x['unit']})" for x in weak[:3]) + "."
    if not strong and not weak: s += " Balanced: mid-range on the selected criteria."
    return head + cons + s
