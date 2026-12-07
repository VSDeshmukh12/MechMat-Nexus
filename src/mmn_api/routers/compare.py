from fastapi import APIRouter, Depends
from ..deps import get_state
from ..schemas import CompareRequest, CompareResponse
from ..services.compare import compare

router = APIRouter(prefix="/api", tags=["Comparison"])

@router.post("/compare", response_model=CompareResponse, summary="Compare 2-6 materials using dataset values only",
             responses={404: {"description": "One or more material ids not found"}})
def compare_endpoint(req: CompareRequest, state=Depends(get_state)):
    return compare(state, req.ids, req.properties)
