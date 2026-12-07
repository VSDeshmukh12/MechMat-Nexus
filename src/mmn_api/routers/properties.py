from fastapi import APIRouter, Depends
from mmn.labels import CRITERIA, DATA_DISCLOSURES
from ..deps import get_state
from ..schemas import PropertiesResponse
from ..services.common import ApiError
from ..services.predict import task_requirements

router = APIRouter(prefix="/api", tags=["Properties"])

@router.get("/properties", response_model=PropertiesResponse, summary="Properties, units, prediction targets and required inputs")
def properties(state=Depends(get_state)):
    if not state.data_ok: raise ApiError(503, "Dataset is not loaded; see /api/health")
    A = state.alts; n = len(A)
    targets = {}
    for t, r in state.registry.items(): targets.setdefault(r["target"], []).append(t)
    props = [dict(code=k, label=v["label"], unit=v["unit"], direction=v["direction"], derived=v["derived"], alternatives_with_value=int(A[k].notna().sum()),
                  share_of_alternatives=float(A[k].notna().mean()), can_be_constraint=True, can_be_ranking_criterion=True, prediction_targets=targets.get(k, [])) for k, v in CRITERIA.items()]
    tasks = [task_requirements(state, t) for t in state.registry]
    return dict(properties=props, prediction_tasks=tasks, families=sorted(set(A["family"])), heat_treatment_classes=sorted({c for L in A["ht_classes"] for c in L}),
                standards=sorted({s for L in A["standards"] for s in L}),
                excluded_fields={"pH": "Undocumented meaning in the source dataset; excluded from all models and recommendations.", "G": "Shear modulus: 51 source values were inconsistent with E and Poisson's ratio and were set to missing; not used as a model input.",
                                 "Use": "Rule-derived label in the supplied material.csv; not measured data and not a target."},
                disclosures=list(DATA_DISCLOSURES))
