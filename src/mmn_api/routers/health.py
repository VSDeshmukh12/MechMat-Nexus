import time
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from .. import API_VERSION
from ..deps import get_state
from ..schemas import HealthResponse

router = APIRouter(prefix="/api", tags=["Health"])

@router.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse, "description": "Dataset could not be loaded"}},
            summary="Application, dataset and model status")
def health(state=Depends(get_state)):
    warns = []
    ds = dict(loaded=state.data_ok, detail=state.data_error or (f"{len(state.clean)} records, {len(state.alts)} unique alternatives" if state.data_ok else None))
    models = {t: dict(loaded=t in state.models, detail=state.model_errors.get(t) or ("; ".join(state.model_warnings.get(t, [])) or None)) for t in (state.registry or {})}
    if "_registry" in state.model_errors: models["_registry"] = dict(loaded=False, detail=state.model_errors["_registry"])
    mm = dict(loaded=bool(state.metrics), detail=state.metrics_error)
    versions = {r.get("sklearn_version") for r in state.registry.values()}
    if versions and state.sklearn_runtime not in versions: warns.append(f"scikit-learn {state.sklearn_runtime} differs from the version that trained the models ({sorted(versions)}). Re-run scripts/03_train_models.py to retrain locally.")
    for t, w in state.model_warnings.items(): warns.append(f"{t}: {w[0]}")
    all_models = bool(state.registry) and all(v["loaded"] for k, v in models.items() if k != "_registry") and "_registry" not in models
    status = "unavailable" if not state.data_ok else ("ok" if all_models and mm["loaded"] and not warns else "degraded")
    body = dict(status=status, api_version=API_VERSION, uptime_seconds=round(time.time() - state.started, 1), dataset=ds, models=models, model_metrics=mm,
                sklearn_runtime_version=state.sklearn_runtime, warnings=warns)
    return JSONResponse(body, status_code=503 if status == "unavailable" else 200)
