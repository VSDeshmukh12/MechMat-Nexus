# MechMat Nexus - Frontend (Milestone 5, hardened in M6)

React 18 + TypeScript + Tailwind CSS 3 + Recharts + React Router, built with Vite. Everything shown comes from the FastAPI backend; no statistic, material or prediction is hard-coded in the UI.

## Run (Windows PowerShell) - NOT yet tested on Windows
```powershell
cd C:\Users\deshm\Projects\MechMat_Nexus
# easiest: .\run_app.ps1 starts both (M6)
.\run_api.ps1                 # window 1: backend on http://127.0.0.1:8000
.\run_frontend.ps1            # window 2: frontend on http://127.0.0.1:5173  (first run: npm ci)
.\run_frontend.ps1 -Build     # alternative: type-check, production build, preview
```
Needs Node.js 18+ (tested here with Node 22 on Linux). API address: `VITE_API_BASE_URL` (see `frontend/.env.example`, default `http://127.0.0.1:8000`). The backend's CORS allows only ports 5173/3000; if 5173 is busy the dev server stops (`--strictPort`) rather than silently moving to a port the API would refuse.

## Pages
| Page | Endpoints | What to look for |
|---|---|---|
| Dashboard | health, properties, materials, model-performance | service state, counts, coverage and R² charts |
| Material Explorer | materials, materials/{id}, properties | search, filters, sort, pagination, detail, strength-vs-density chart |
| Prediction Studio | properties, predict | orange dashed estimate card, typical error, LOFO reliability, warnings, defaulted inputs |
| Recommendation | properties, recommend | constraints, weight sliders, funnel, ranking, sensitivity, TOPSIS explainer |
| Comparison | materials, compare | 2-6 materials, direction-aware best marks, radar |
| Explainable AI | model-performance, predict, materials | permutation importance, LOFO, all models, live response curve |
| About | health, properties | live status, data limits, label legend |

## Honesty rules built into the UI
- Dataset values carry a blue "Dataset value" badge; model output is always an orange dashed box labelled "Model estimate / Not a measurement" (context-only tasks say "Typical Property Estimate").
- A missing value is shown as "no dataset value" / "-", never 0; charts omit such points and say how many were plotted.
- The API's `degraded` / `unavailable` status, and any network failure, produces a banner on every page. The scikit-learn version warning is shown verbatim, with the installed version.
- SHAP is not used (not installed); explanations are permutation importance, leave-one-family-out tests and a response curve built from real `/api/predict` calls.

## Structure
`src/api` (client, endpoints, types, cache) - the only place that talks to the network. `src/context` (health polling every 30 s, comparison selection saved in localStorage). `src/components/ui|layout`, `src/pages`, `src/lib`, `src/hooks`.

## Tests
- `npm test` - 20 Vitest unit tests (API client, error mapping, formatting, status banner for degraded / 503 / offline).
- `node tests-e2e/e2e.cjs` - 41 Playwright browser checks against the real built frontend and the real running API (counts, rank-1 material, scores and predicted values are compared with direct API calls). Degraded / unavailable / offline / HTTP-500 states are simulated by intercepting requests inside the test only. Needs `npm i -D playwright` and `npx playwright install chromium` on your machine; results in `frontend/tests-e2e/E2E_RESULTS.txt`.
- Backend: `python -m unittest discover -s tests` (114) and `python scripts/05_verify.py` (30 checks) are unchanged and still pass.

## Known limits
- Windows and non-Chromium browsers are untested. Browser tests were run at 1360 px and 390 px widths only.
- Charts are readable but the table view / screen-reader text alternatives for charts are limited to the tables beside them.
- No automated test covers every control; the E2E suite covers the main flow of each page.
