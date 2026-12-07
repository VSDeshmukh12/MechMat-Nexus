from fastapi import APIRouter, Depends
from ..deps import get_state
from ..schemas import RecommendRequest, RecommendResponse
from ..services.common import ApiError
from mmn.recommend import recommend, RequestError

router = APIRouter(prefix="/api", tags=["Recommendation"])

@router.post("/recommend", response_model=RecommendResponse, summary="TOPSIS material recommendation",
             description="Calls the validated TOPSIS engine directly: family filter -> mandatory constraints -> complete-case check on ranking criteria -> TOPSIS -> explanations -> optional weight sensitivity. "
                         "Missing values are never imputed; identical listings are counted once. See docs/TOPSIS_METHODOLOGY.md.")
def recommend_endpoint(req: RecommendRequest, state=Depends(get_state)):
    if not state.data_ok: raise ApiError(503, "Dataset is not loaded; see /api/health")
    try: return recommend(state.alts, req.model_dump())
    except RequestError as e: raise ApiError(422, str(e))
