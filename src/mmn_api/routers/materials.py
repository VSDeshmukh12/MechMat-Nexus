from typing import Annotated, Optional
from fastapi import APIRouter, Depends, Query
from ..deps import get_state
from ..schemas import MaterialDetail, MaterialPage
from ..services import materials as svc

router = APIRouter(prefix="/api", tags=["Materials"])

@router.get("/materials", response_model=MaterialPage, summary="List, search and filter materials (unique alternatives)")
def list_materials(q: Annotated[Optional[str], Query(description="Words to find in the material name or its alternative listings (all words must match)", max_length=100)] = None,
                   family: Annotated[Optional[str], Query(description="Exact family name, see /api/properties")] = None,
                   standard: Annotated[Optional[str], Query(description="Standard, e.g. ANSI, DIN, GOST")] = None,
                   has: Annotated[Optional[list[str]], Query(description="Only materials that have a dataset value for ALL of these property codes (repeat the parameter)")] = None,
                   page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=200)] = 25,
                   sort_by: str = "name", order: Annotated[str, Query(pattern="^(asc|desc)$")] = "asc", state=Depends(get_state)):
    return svc.list_materials(state, q, family, standard, has, page, page_size, sort_by, order)

@router.get("/materials/{material_id}", response_model=MaterialDetail, summary="Material details, source listings and data-quality notes",
            responses={404: {"description": "Unknown material id"}})
def material_detail(material_id: str, state=Depends(get_state)):
    return svc.material_detail(state, material_id)
