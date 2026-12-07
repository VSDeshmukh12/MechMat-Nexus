# MMN Backend API (Milestone 4)

FastAPI service over the validated engine (`src/mmn`) and the saved models. **Start:** `.\run_api.ps1`  ->  **interactive docs (Swagger UI): http://127.0.0.1:8000/docs**  (ReDoc: `/redoc`, OpenAPI JSON: `/openapi.json`).
Everything is loaded once at start-up from CSV/JSON/joblib files (no database). All numbers in responses come from the dataset, the saved evaluation files or the saved models; nothing is hard-coded.
Windows compatibility has **not been verified on Windows** (built and tested on Linux); see README for what was and was not checked.

## Conventions
- JSON in, JSON out, UTF-8. Missing values are `null` (never 0, never imputed). Responses never contain NaN/Infinity.
- Errors: `{"detail": "<message>"}` (business rules) or `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}` (schema validation). Codes: **200** ok, **404** unknown material id/route/task, **405** wrong method, **422** invalid input, **500** unexpected error (`error_id` logged, no internals leaked), **503** dataset/models/metrics not loaded.
- Request bodies reject unknown fields (typos give 422).
- CORS allows `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:3000`, `http://127.0.0.1:3000` (GET/POST). Change with the environment variable `MMN_CORS_ORIGINS` (comma separated). Log level: `MMN_LOG_LEVEL`.
- A **material id** is the 10-character `id` returned by `/api/materials`: one id = one unique alternative (identical property vectors across standards are merged; see TOPSIS methodology).

## Endpoints
| Method & path | Purpose |
|---|---|
| `GET /api/health` | Status, dataset/model/metrics loading, scikit-learn version warning |
| `GET /api/materials` | List/search/filter/sort/paginate materials |
| `GET /api/materials/{material_id}` | Properties, standards, alternative listings, source records, data-quality notes |
| `GET /api/properties` | Properties + units + direction, prediction tasks with required inputs, families, excluded fields |
| `POST /api/predict` | Model estimate for a validated task |
| `POST /api/recommend` | TOPSIS recommendation (calls `mmn.recommend.recommend` directly) |
| `POST /api/compare` | Side-by-side comparison of 2-6 materials |
| `GET /api/model-performance` | Grouped CV, hold-out, leave-one-family-out, limitations |

### GET /api/health
`status` is `ok`, `degraded` (some model/metrics failed or scikit-learn version differs from training; API still serves other endpoints) or `unavailable` (dataset not loaded, HTTP 503).
Live example: status `ok`, dataset detail "1552 records, 1299 unique alternatives", 6/6 models loaded.

### GET /api/materials
Query: `q` (words that must all appear in the name or an alternative listing, case-insensitive), `family`, `standard`, `has` (repeatable property code; material must have a dataset value for all), `sort_by` (`name`, `Su`, `Sy`, `Ro`, `E`, `A5`, `Bhn`, `HV`, `Su_per_Ro`, `Sy_per_Ro`; missing values always last), `order` (`asc`/`desc`), `page` (>=1), `page_size` (1-200, default 25). A page beyond the end returns an empty `items` list.
Unknown `family`, `standard`, `has` or `sort_by` -> 422.

### GET /api/materials/{material_id}
Returns `properties`, `property_info` (label/unit/available), `missing_properties`, `also_listed_as`, `standards`, `source_records` (every dataset row merged into this material, with the heat-treatment text, Sy specification-limit flag and shear-modulus quality), `data_quality_notes` and `disclosures`. Unknown id -> 404.

### GET /api/properties
Lists the 9 selectable properties (`Su Sy Ro E A5 Bhn HV Su_per_Ro Sy_per_Ro`) with unit, benefit/cost direction, availability counts, and `prediction_tasks` with `numeric_inputs` (training range, `required`), `categorical_inputs` (allowed values) and `target_is_never_an_input: true`. `excluded_fields` explains `pH`, `G`, `Use`.

### POST /api/predict
Body: `task`, `inputs` (numeric), `family`, `heat_treatment_class` (default `unspecified`), `allow_family_defaults` (default true).

| task | predicts | required inputs | label |
|---|---|---|---|
| `Sy_from_Su` | Sy (MPa) | `Su` | Model estimate (property-to-property relationship) |
| `Su_from_Sy` | Su (MPa) | `Sy` | Model estimate (property-to-property relationship) |
| `A5_from_Su_Sy` | A5 (%) | `Su`, `Sy` | Model estimate (property-to-property relationship) |
| `Bhn_from_Su` | Bhn (HB) | `Su` (families: steel, aluminium, cast iron only) | Model estimate (property-to-property relationship) |
| `Su_context_only` | Su (MPa) | none | **Typical Property Estimate** |
| `Sy_context_only` | Sy (MPa) | none | **Typical Property Estimate** |

Optional numeric context `E`, `Ro`, `mu`: if omitted they are set to the **median of the chosen family in the dataset** and listed in `defaulted_inputs` (set `allow_family_defaults=false` to require them). Rules enforced: the target can never be an input (422), only the task's own inputs are accepted, values must be positive/finite and physically sensible, `family`/`heat_treatment_class` must be ones the task was trained on. Values outside the training range are answered with an **Extrapolation warning**.
Every response has `is_experimental_measurement: false`, `data_origin: "machine-learning model estimate"`, `model_name`, `model_metrics` (grouped-CV and hold-out, read from the evaluation files), `typical_error` (hold-out MAE; **not** a prediction interval - `prediction_interval` is always null), `input_requirements`, `warnings` and `family_generalisation` (the real leave-one-family-out R2/MAE for the requested family plus a plain-language reading).

Live example (`Sy_from_Su`, Su=500, steel, normalized): predicted **263.1 MPa**, label "Model estimate (property-to-property relationship)", hold-out MAE 42.7 MPa. Warnings returned:
- Model estimate learned from handbook data. It is NOT an experimental measurement.
- Defaulted inputs (family medians, not user data): E, Ro, mu.
- Validity is limited to the material families listed in family_generalisation.families_in_training. For other materials (polymers, ceramics, other alloy classes) no validation exists, and cross-family tests in this project show weak transfer for some targets.

Live example (`Su_context_only`, aluminium, wrought): **284.3 MPa**, label "**Typical Property Estimate**". This is a typical value for the class, not a prediction for a specific grade.
Error example: sending the target as input -> 422 `{"detail": "'Sy' is the target of task 'Sy_from_Su' and can never be used as an input."}`.

### POST /api/recommend
Body (all fields validated; unknown fields rejected):
```json
{
 "constraints": [
  {
   "property": "Su",
   "min": 400
  },
  {
   "property": "Sy",
   "min": 250
  },
  {
   "property": "Ro",
   "max": 3000
  }
 ],
 "criteria": [
  {
   "property": "Su",
   "weight": 3
  },
  {
   "property": "Sy",
   "weight": 2
  },
  {
   "property": "Ro",
   "weight": 2
  },
  {
   "property": "A5",
   "weight": 1
  }
 ],
 "top_n": 5,
 "sensitivity_samples": 300
}
```
`constraints` are mandatory hard filters (inclusive `min`/`max`) applied before ranking; `criteria` carry relative `weight`s (>=0, not all zero) and an optional `direction` override (`benefit`/`cost`); `families` filters by family; `top_n` 1-500 or null for all; `sensitivity` (default true), `sensitivity_samples` 10-5000, `sensitivity_seed`; `include_excluded` lists excluded materials with reasons. The behaviour is exactly that of the tested engine: missing constraint property -> excluded with reason; missing ranking criterion -> not ranked (listed in `not_rankable`); duplicates counted once (`also_listed_as`); undefined TOPSIS score -> `null` (n/a); no predictions used; disclosures returned. A request that no material satisfies returns **200** with an explanatory `messages` entry and an empty ranking.
Live example: funnel {'records_in_dataset': 1552, 'unique_alternatives': 1299, 'excluded_by_family_filter': 0, 'failed_constraints': 1265, 'excluded_only_because_property_missing': 0, 'passed_constraints': 34, 'not_ranked_missing_criterion_values': 0, 'ranked': 34}; #1 "ANSI Aluminum Alloy 7178-T6 Wrought" (TOPSIS 0.697). Explanation: "Ranked #1 of 34 qualifying alternatives with TOPSIS closeness 0.697 (1 = best possible, 0 = worst possible among these candidates). It meets all 3 mandatory requirement(s): Su 607 MPa >= 400 MPa; Sy 538 MPa >= 250 MPa; Ro 2,700 kg/m³ <= 3000 kg/m³. Strong on: Su (607 MPa), Sy (538 MPa)." Sensitivity: "Across 300 random weight sets close to yours, 'ANSI Aluminum Alloy 7178-T6 Wrought' (rank 1 with your weights) ranked first in 79% and in the top 3 in 83% of them."

### POST /api/compare
Body: `{"ids": ["<id>", "<id>"], "properties": ["Su","Ro"]}` (`properties` optional; 2-6 unique ids). 404 (with `unknown_ids`) if any id is unknown; 422 for duplicates or wrong counts.
Returns `materials` and a `table` row per property: `values` per id (**null where the dataset has no value**), `share_of_max` (for charts), `best_ids` and `spread` (only when at least two materials have a value; `comparable: false` otherwise), `direction`. `notes` list which materials lack data (never estimated) and warn that HB and HV are never converted. Live example compared 2 materials on 4 properties.

### GET /api/model-performance
Query: `task` (optional), `include_all_models` (default false). Returns for each task: selected model, grouped-CV mean/SD of R2, MAE, RMSE, hold-out R2/MAE/RMSE, mean-baseline comparison, **leave-one-family-out** results per held-out family, shuffled-target check, permutation importance, input requirements, high-dependence inputs, limitations; plus the method description and general limitations. Values are read from `reports/*.csv` (produced by `scripts/03_train_models.py`); weak results are returned as they are (e.g. negative R2 for unseen families).

## Examples
Request bodies and real captured responses are in `docs/api_examples/` (`requests/` = bodies).
PowerShell:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod "http://127.0.0.1:8000/api/materials?q=7075&family=Aluminium%20alloy&page_size=5"
Invoke-RestMethod http://127.0.0.1:8000/api/predict -Method Post -ContentType "application/json" -InFile .\docs\api_examples\requests\predict_property_to_property.json
Invoke-RestMethod http://127.0.0.1:8000/api/recommend -Method Post -ContentType "application/json" -InFile .\docs\api_examples\requests\recommend.json | Select-Object -ExpandProperty ranking | Select-Object rank, name, topsis_score
Invoke-RestMethod http://127.0.0.1:8000/api/compare -Method Post -ContentType "application/json" -InFile .\docs\api_examples\requests\compare.json
Invoke-RestMethod "http://127.0.0.1:8000/api/model-performance?task=Bhn_from_Su" | ConvertTo-Json -Depth 8
```
curl (`curl.exe` on Windows):
```
curl.exe -X POST http://127.0.0.1:8000/api/predict -H "Content-Type: application/json" --data "@docs/api_examples/requests/predict_property_to_property.json"
```
Python:
```python
import requests
r = requests.post("http://127.0.0.1:8000/api/recommend", json={"criteria": [{"property": "Su", "weight": 2}, {"property": "Ro", "weight": 1}], "constraints": [{"property": "Su", "min": 400}], "top_n": 3})
print(r.json()["ranking"][0]["name"])
```
(`requests` is not in requirements.txt; install it only if you want this example.)

## Code layout
`src/mmn_api/`: `main.py` (app factory, CORS, logging, error handlers), `config.py`, `state.py` (one-time loading), `schemas.py` (Pydantic), `routers/` (one file per area), `services/` (materials, predict, compare, performance - business logic, no web code). Engine: `src/mmn/` (unchanged since Milestone 3; the API only imports it).
