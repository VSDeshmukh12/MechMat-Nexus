import math
import pandas as pd
from mmn.labels import PROPERTY_ORDER

class ApiError(Exception):
    """Business-rule error carrying an HTTP status (mapped by an exception handler)."""
    def __init__(self, status: int, message: str, **extra): self.status, self.message, self.extra = status, message, extra; super().__init__(message)

def num(v):
    if v is None or (isinstance(v, float) and math.isnan(v)) or pd.isna(v): return None
    return float(v)
def props_of(row): return {p: num(row[p]) for p in PROPERTY_ORDER}
def clean_nan(o):
    if isinstance(o, dict): return {k: clean_nan(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean_nan(v) for v in o]
    if isinstance(o, float): return None if not math.isfinite(o) else o
    try:
        import numpy as np
        if isinstance(o, np.floating): return None if not math.isfinite(float(o)) else float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.bool_): return bool(o)
    except ImportError: pass
    return o
def get_alt(state, material_id):
    if not state.data_ok: raise ApiError(503, "Dataset is not loaded; see /api/health")
    if material_id not in state.alts.index: raise ApiError(404, f"Material '{material_id}' not found")
    return state.alts.loc[material_id]
