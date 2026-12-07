"""Pydantic request/response schemas (OpenAPI is generated from these)."""
from typing import Annotated, Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field
from mmn.labels import CRITERIA

Finite = Annotated[float, Field(allow_inf_nan=False)]
PropertyCode = Literal[tuple(CRITERIA)]          # Su, Sy, Ro, E, A5, Bhn, HV, Su_per_Ro, Sy_per_Ro
class Strict(BaseModel): model_config = ConfigDict(extra="forbid")
class Loose(BaseModel): model_config = ConfigDict(extra="allow")

# ---------------- health ----------------
class ComponentStatus(Loose):
    loaded: bool
    detail: Optional[str] = None
class HealthResponse(Loose):
    status: Literal["ok","degraded","unavailable"]
    api_version: str
    uptime_seconds: float
    dataset: ComponentStatus
    models: dict[str, ComponentStatus]
    model_metrics: ComponentStatus
    sklearn_runtime_version: str
    warnings: list[str]

# ---------------- materials ----------------
class MaterialSummary(Loose):
    id: str
    name: str
    family: str
    standards: list[str]
    n_dataset_records: int
    properties: dict[str, Optional[float]]
    available_properties: list[str]
    data_flags: list[str]
class MaterialPage(Loose):
    items: list[MaterialSummary]
    page: int; page_size: int; total: int; total_pages: int
    filters_applied: dict[str, Any]
    property_units: dict[str, str]
class SourceRecord(Loose):
    record_id: str; standard: str; listing_name: str; heat_treatment_text: Optional[str] = None; heat_treatment_class: str
    description: Optional[str] = None; sy_is_specification_limit: bool; sy_greater_than_su_in_source: bool
    shear_modulus_mpa: Optional[float] = None; shear_modulus_quality: str
class MaterialDetail(Loose):
    id: str; name: str; also_listed_as: list[str]; standards: list[str]; family: str; heat_treatment_classes: list[str]
    n_dataset_records: int; properties: dict[str, Optional[float]]; property_info: dict[str, dict[str, Any]]
    missing_properties: list[str]; source_records: list[SourceRecord]; data_quality_notes: list[str]; disclosures: list[str]

# ---------------- properties ----------------
class PropertyInfo(Loose):
    code: str; label: str; unit: str; direction: str; derived: bool
    alternatives_with_value: int; share_of_alternatives: float
    can_be_constraint: bool; can_be_ranking_criterion: bool; prediction_targets: list[str]
class NumericInput(Loose):
    unit: str; training_min: float; training_max: float; required: bool; default_if_omitted: Optional[str] = None
class PredictionTaskInfo(Loose):
    task: str; target: str; target_unit: str; kind: str; result_label: str; model: str; training_rows: int
    numeric_inputs: dict[str, NumericInput]; categorical_inputs: dict[str, list[str]]; target_is_never_an_input: bool
    high_dependence_inputs: list[str]
class PropertiesResponse(Loose):
    properties: list[PropertyInfo]; prediction_tasks: list[PredictionTaskInfo]
    families: list[str]; heat_treatment_classes: list[str]; standards: list[str]
    excluded_fields: dict[str, str]; disclosures: list[str]

# ---------------- predict ----------------
class PredictRequest(Strict):
    task: str = Field(..., description="One of the validated tasks listed by GET /api/properties")
    inputs: dict[str, Finite] = Field(default_factory=dict, description="Numeric inputs, e.g. {'Su': 500}. E, Ro and mu are optional (family median is used and reported).")
    family: str
    heat_treatment_class: str = "unspecified"
    allow_family_defaults: bool = True
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"task": "Sy_from_Su", "inputs": {"Su": 500}, "family": "Steel / ferrous", "heat_treatment_class": "normalized"}})
class PredictResponse(Loose):
    task: str; target: str; unit: str; predicted_value: float
    result_label: str; is_experimental_measurement: Literal[False] = False; data_origin: str
    model_name: str; model_kind: str
    typical_error: dict[str, Any]; model_metrics: dict[str, Any]
    inputs_used: dict[str, Any]; defaulted_inputs: dict[str, Any]; input_requirements: dict[str, Any]
    warnings: list[str]; family_generalisation: dict[str, Any]; prediction_interval: None = None

# ---------------- recommend ----------------
class ConstraintIn(Strict):
    property: PropertyCode
    min: Optional[Finite] = None
    max: Optional[Finite] = None
class CriterionIn(Strict):
    property: PropertyCode
    weight: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 1.0
    direction: Optional[Literal["benefit","cost"]] = None
class RecommendRequest(Strict):
    criteria: list[CriterionIn] = Field(..., min_length=1, max_length=len(CRITERIA))
    constraints: list[ConstraintIn] = Field(default_factory=list, max_length=len(CRITERIA))
    families: Optional[list[str]] = None
    top_n: Optional[Annotated[int, Field(ge=1, le=500)]] = 10
    sensitivity: bool = True
    sensitivity_samples: Annotated[int, Field(ge=10, le=5000)] = 1000
    sensitivity_seed: int = 42
    include_excluded: bool = False
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "constraints": [{"property": "Su", "min": 400}, {"property": "Sy", "min": 250}, {"property": "Ro", "max": 3000}],
        "criteria": [{"property": "Su", "weight": 3}, {"property": "Sy", "weight": 2}, {"property": "Ro", "weight": 2}, {"property": "A5", "weight": 1}],
        "top_n": 5}})
class RecommendResponse(Loose):
    request: dict[str, Any]; funnel: dict[str, int]; criteria: list[dict[str, Any]]; ranking: list[dict[str, Any]]
    total_ranked: int; not_rankable: list[dict[str, Any]]; not_rankable_truncated: bool
    disclosures: list[str]; method: str; messages: list[str]; sensitivity: dict[str, Any]

# ---------------- compare ----------------
class CompareRequest(Strict):
    ids: list[str] = Field(..., min_length=2, max_length=6, description="2-6 material ids from GET /api/materials")
    properties: Optional[list[PropertyCode]] = None
class CompareResponse(Loose):
    materials: list[dict[str, Any]]; table: list[dict[str, Any]]; notes: list[str]; disclosures: list[str]

# ---------------- performance ----------------
class PerformanceResponse(Loose):
    tasks: list[dict[str, Any]]; method: dict[str, Any]; limitations: list[str]; source_files: list[str]
