from fastapi import APIRouter, Depends
from ..deps import get_state
from ..schemas import PredictRequest, PredictResponse
from ..services import predict as svc

router = APIRouter(prefix="/api", tags=["Prediction"])

@router.post("/predict", response_model=PredictResponse, summary="Model estimate of one property (validated tasks only)",
             description="Returns a MODEL ESTIMATE, never a measurement. Context-only tasks are labelled 'Typical Property Estimate'. "
                         "The target property can never be an input. See GET /api/properties for each task's required inputs.")
def predict(req: PredictRequest, state=Depends(get_state)):
    return svc.predict(state, req)
