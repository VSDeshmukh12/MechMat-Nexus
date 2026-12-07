# MechMat Nexus (MMN) - AI-Powered Engineering Material Intelligence Platform

**Full title:** AI-Based Intelligent Material Selection and Mechanical Property Prediction System Using Hybrid Machine Learning and Deep Learning.

A complete working application (Milestones 1-6): dataset audit and cleaning, machine-learning property models, a TOPSIS material recommendation engine, a FastAPI backend and a React + TypeScript + Tailwind web frontend with seven pages (Dashboard, Material Explorer, Property Prediction Studio, Material Recommendation, Material Comparison, Explainable AI, About).
The project is independent of any other project; the original dataset is kept untouched in `data\original\` (SHA-256 in `data\ORIGINAL_SHA256.txt`).

> **Status:** M1-M5 delivered earlier; **M6 = integration testing and hardening** (this ZIP). All tests below were run on **Linux (cloud)**. **Windows compatibility has NOT been verified** - the PowerShell scripts were written and reviewed but never executed on Windows. See `docs\TEST_REPORT.md` and `docs\KNOWN_LIMITATIONS.md`.

## Quick start on Windows (PowerShell) - UNVERIFIED on Windows
Requirements: **Python 3.11+** (tested with 3.13 on Linux; tick "Add python.exe to PATH") and **Node.js 18+** (tested with 22 on Linux).
```powershell
cd C:\Users\deshm\Projects\MechMat_Nexus
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass     # only if scripts are blocked in this window
.\run_all.ps1      # ONCE: creates .venv, installs pinned packages, rebuilds data + models, runs 30 checks and 114 tests (2-4 min)
.\run_app.ps1      # starts the API in a new window, waits for it, then starts the frontend; opens http://127.0.0.1:5173
```
Manual alternative (two windows): `.\run_api.ps1` then `.\run_frontend.ps1` (add `-Build` for a production build + preview). API docs: http://127.0.0.1:8000/docs . If a script fails, the message says which step failed; nothing is silently skipped.

## Architecture (short)
`data/` (original + cleaned CSV) -> `scripts/` (clean, train, verify, report) -> `models/` (6 scikit-learn models + registry) -> `src/mmn` (TOPSIS engine) -> `src/mmn_api` (FastAPI, 8 endpoints) -> `frontend/` (React app, calls only the API). Details: `docs\ARCHITECTURE.md`.

## Tests (summary of the M6 run on Linux; full detail in `docs\TEST_REPORT.md`)
| Test set | Result |
|---|---|
| Data / model checks (`scripts\05_verify.py`) | 30 / 30 passed |
| Backend + engine unit tests (`python -m unittest discover -s tests`) | 114 / 114 passed |
| Live-API integration tests (`tests_integration\test_live_api.py`, new in M6) | 26 / 26 passed |
| Frontend unit tests (Vitest) | 23 / 23 passed |
| Frontend production build | passed |
| Browser tests, M5 suite (`frontend\tests-e2e\e2e.cjs`) | 41 / 41 passed (production build and dev server) |
| Browser tests, M6 suite (`tests_integration\run_m6_browser.sh`) | 65 / 65 passed (production build and dev server) |
Not tested: Windows, other browsers than Chromium, real-world load.

## What M6 changed (no ML / TOPSIS / data change - verified byte-identical to the M5 baseline)
- Fixed: with `.\run_frontend.ps1` (dev server) pages sharing a cached request could stay on "loading" forever (React StrictMode aborted the shared request). Production build was not affected. Regression test added.
- Fixed: the status banner blamed scikit-learn for every "degraded" state; it now names missing models when that is the cause.
- `run_all.ps1` now stops at the first failing step (it used to print "Done" regardless); new `run_app.ps1`.
- New tests: live-API (26) and browser (65) including real degraded, missing-model, missing-dataset and killed-backend situations.

## Milestone 2 detail: what run_all.ps1 does (data pipeline)
```powershell
# 1. Extract the ZIP, e.g. to C:\Users\deshm\Projects\MechMat_Nexus, then:
cd C:\Users\deshm\Projects\MechMat_Nexus
# 2. (only if scripts are blocked in this window)
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
# 3. One command: create .venv, install packages, clean data, train, plot, verify (about 2-4 minutes)
.\run_all.ps1
```
Manual steps instead:
```powershell
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt          # if a pinned version is not found: pip install -r requirements-loose.txt
python scripts\02_clean_dataset.py       # -> data\processed\materials_clean.csv, reports\CLEANING_LOG.md
python scripts\03_train_models.py        # -> models\*.joblib, reports\metrics_*.csv
python scripts\04_make_plots.py          # -> reports\figures\*.png
python scripts\06_write_reports.py       # -> reports\MODEL_EVALUATION_SUMMARY.md, docs\INPUT_REQUIREMENTS.md
python scripts\05_verify.py              # 30 automated checks, must print "30/30 checks passed"
python -m unittest discover -s tests -v  # 51 engine tests + 63 API tests (114), must end with OK
python scripts\07_sample_recommendations.py   # -> reports\sample_recommendations\
```
Saved `.joblib` models only load safely with the scikit-learn version that trained them (see `requirements.txt`). Re-running step 3 on your PC retrains them locally. Metrics can differ in the last decimals across library versions/platforms; the cloud-trained results are in `reports\`.

## Key files
| File | Content |
|---|---|
| `reports\DATASET_AUDIT_REPORT.md`, `docs\DATA_DICTIONARY.md` | Milestone 1 audit |
| `reports\CLEANING_LOG.md`, `data\processed\materials_clean.csv` | Cleaning result (no rows dropped; flags only) |
| `reports\MODEL_EVALUATION_SUMMARY.md` | Results, validation, limitations (read this first) |
| `docs\INPUT_REQUIREMENTS.md` | Required inputs per prediction target |
| `reports\figures\` | Actual-vs-predicted, model comparison, importance, residuals, leave-one-family-out |
| `models\model_registry.json` | Model metadata used by the later API |

## Milestone 3: recommendation engine (TOPSIS)
```powershell
# ready-made requests (JSON) in examples\requests\
python scripts\recommend_cli.py --request examples\requests\lightweight_structural.json
# or flags: mandatory constraints (--min/--max) and weighted ranking criteria
python scripts\recommend_cli.py --min Su=400 --min Sy=250 --max Ro=3000 --criterion Su=3 --criterion Sy=2 --criterion Ro=2 --family "Aluminium alloy"
# interactive prompts
python scripts\recommend_cli.py --interactive
# full structured output (what the future API will return)
python scripts\recommend_cli.py --request examples\requests\hardness_required.json --json
```
Properties: `Su Sy Ro E A5 Bhn HV Su_per_Ro Sy_per_Ro`. Methodology: `docs\TOPSIS_METHODOLOGY.md`. Samples: `reports\sample_recommendations\SAMPLE_RECOMMENDATIONS.md`.
Library use: `from mmn.recommend import recommend` (code in `src\mmn\`, no web framework dependency).

## Milestone 4: backend API (FastAPI)
```powershell
# after .\run_all.ps1 has created .venv and trained the models on this PC:
.\run_api.ps1                      # starts http://127.0.0.1:8000   (options: -Port 8001  -Reload)
```
Exact command it runs (from the project folder, venv active): `python -m uvicorn mmn_api.main:app --app-dir src --host 127.0.0.1 --port 8000`
- **Interactive API documentation: http://127.0.0.1:8000/docs**  |  health check: http://127.0.0.1:8000/api/health
- Endpoints: `GET /api/health`, `GET /api/materials`, `GET /api/materials/{id}`, `GET /api/properties`, `POST /api/predict`, `POST /api/recommend`, `POST /api/compare`, `GET /api/model-performance`.
- Full documentation, request/response schemas and examples: `docs\API_DOCUMENTATION.md`; captured real responses: `docs\api_examples\`.
- Quick test in a second PowerShell window: `Invoke-RestMethod http://127.0.0.1:8000/api/health`
- If the health check says `degraded` with a scikit-learn version warning, re-run `scripts\03_train_models.py` (or `.\run_all.ps1`) so the models are retrained with the version installed on your PC.
- CORS is enabled for the React dev servers on `localhost:5173` and `localhost:3000`; change with `$env:MMN_CORS_ORIGINS = "http://localhost:4000"` before starting.

### Windows compatibility status
NOT verified on Windows. Built and tested on Linux (Python 3.13). What was done to reduce risk: all paths use `pathlib` relative to the project folder (tested from another working directory), all text files are read/written as UTF-8 explicitly, models are retrained locally by `run_all.ps1` so scikit-learn versions match, pinned package versions are available as Windows wheels for Python 3.10-3.13 as far as I know (not confirmed here), and `run_api.ps1` uses only standard PowerShell. Please report any error text from your first run.

## Milestone 5: web frontend (React + TypeScript)
Start with `.\run_app.ps1` (or `.\run_api.ps1` + `.\run_frontend.ps1`) and open http://127.0.0.1:5173. Seven pages: Dashboard, Material Explorer, Prediction Studio, Recommendation, Comparison, Explainable AI, About. Details, tests and limits: `docs/FRONTEND.md`.

## Milestone 6: integration and hardening
See `docs\TEST_REPORT.md`, `docs\ARCHITECTURE.md`, `docs\KNOWN_LIMITATIONS.md`, `GIT_LOG.txt`, `DEVELOPMENT_LOG.md`.
