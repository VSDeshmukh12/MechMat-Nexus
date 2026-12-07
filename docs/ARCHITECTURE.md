# MechMat Nexus - Architecture (as built, M1-M6)

```
 data/original/Data.csv  (untouched, SHA-256 recorded)
        |  scripts/02_clean_dataset.py  (flags, no silent fixes)
        v
 data/processed/materials_clean.csv ──► scripts/03_train_models.py ──► models/*.joblib + model_registry.json
        |                                        |  scripts/05_verify.py (30 checks), 04 plots, 06 reports
        |                                        v
        |                                reports/*.csv  (grouped CV, hold-out, leave-one-family-out, permutation importance)
        v
 src/mmn      pure Python engine: data.py (unique alternatives), topsis.py, sensitivity.py, recommend.py, labels.py
        v
 src/mmn_api  FastAPI: state.py loads dataset + 6 models + metrics ONCE at start-up; routers = health, materials, properties,
              predict, recommend, compare, performance; schemas.py (Pydantic v2, unknown fields rejected, NaN/Inf rejected)
        v  HTTP/JSON  (http://127.0.0.1:8000, CORS only for localhost:5173 and :3000)
 frontend/    React 18 + TypeScript (strict) + Tailwind + Recharts + React Router; src/api (client, endpoints, cache),
              src/context (health polling every 30 s, compare selection), src/pages (7 pages), src/components, src/hooks/useAsync
```

## Key design rules (all enforced by tests)
- **Data stays honest:** missing property = `null` in the API and "no dataset value" in the UI, never 0. pH is not exposed.
- **Predictions are estimates:** every prediction response says it is a model estimate (`is_experimental_measurement=false`); context-only tasks are labelled "Typical Property Estimate".
- **One source of truth:** the frontend contains no material data or statistics; every number comes from the API.
- **Health states:** `ok`, `degraded` (e.g. scikit-learn version differs from training, or a model file missing), `unavailable` (dataset not loaded, HTTP 503), plus `offline` (frontend cannot reach the API). The frontend banner explains the actual cause.
- **Engine independence:** `src/mmn` has no web-framework dependency; the API calls `mmn.recommend.recommend` directly.

## Endpoints
`GET /api/health`, `GET /api/materials` (search, filters, sort, paging), `GET /api/materials/{id}`, `GET /api/properties`, `GET /api/model-performance`, `POST /api/predict`, `POST /api/recommend`, `POST /api/compare`. Schemas: `docs/API_DOCUMENTATION.md`; live Swagger UI at `/docs`.

## ML models (unchanged since M2)
Six scikit-learn models (`Sy_from_Su`, `Su_from_Sy`, `A5_from_Su_Sy`, `Bhn_from_Su`, `Su_context_only`, `Sy_context_only`). No neural network (ANN not justified by the data). Explainability = permutation importance (SHAP not installed).

## Frontend request flow
Page -> `useAsync` (cancels on unmount) -> `api/endpoints` -> `api/client.request` (timeout 30 s, typed errors: network / timeout / http / parse) -> API. Responses that never change while the API runs (properties, metrics, full material list) go through `api/cache.cached`; since M6 a caller that inherits an aborted shared request starts its own.

## Start-up scripts (PowerShell; NOT executed on Windows)
`run_all.ps1` (setup + all backend checks, stops on first failure) -> `run_app.ps1` (API in a new window, waits for `/api/health`, then frontend) or `run_api.ps1` / `run_frontend.ps1` separately.

## Test code
`tests/` (114 backend/engine), `tests_integration/` (live API, failure-mode backends, M6 browser runner), `frontend/src/**/*.test.ts(x)` (23), `frontend/tests-e2e/` (browser suites).
