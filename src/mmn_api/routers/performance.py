from typing import Annotated, Optional
from fastapi import APIRouter, Depends, Query
from ..deps import get_state
from ..schemas import PerformanceResponse
from ..services.performance import model_performance

router = APIRouter(prefix="/api", tags=["Model performance"])

@router.get("/model-performance", response_model=PerformanceResponse, summary="Grouped CV, hold-out and leave-one-family-out results (read from the saved evaluation files)")
def model_performance_endpoint(task: Annotated[Optional[str], Query(description="Limit to one task")] = None,
                               include_all_models: Annotated[bool, Query(description="Include every compared model, not only the selected one")] = False, state=Depends(get_state)):
    return model_performance(state, task, include_all_models)
