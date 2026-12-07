# DEVELOPMENT LOG
## 2026-12-05 — Milestone 1 (audit stage)
- Extracted supplied archive into data/raw_zip_extract; copied originals to data/original (read-only) with SHA-256.
- Wrote scripts/01_audit_dataset.py (read-only), reports/DATASET_AUDIT_REPORT.md, docs/DATA_DICTIONARY.md.
- Verified: Data.csv 1552x15; material.csv derived from it; `Use` = hard-coded rule (recomputed, 100% match).
- Not done yet: cleaning script, cleaned dataset, any model training, frontend.
- Environment note: work is in a cloud workspace (/home/claude/MechMat_Nexus), not C:\Users\deshm\Projects\MechMat_Nexus. Backup project untouched/unreachable.

## 2026-12-05 — Milestone 2 (cleaning + ML)
- 02_clean_dataset.py: no rows dropped; 51 G set to missing (flag, original kept); 8 Sy spec limits flagged; family + heat-treatment class derived by rules; validation groups = connected components of identical numeric signature / same Material name (884 groups).
- Unit checks: E, Ro, Su/Bhn, G-E-mu consistent with MPa / kg/m3 / HB. Su/HV is consistent only for steel excluding case-hardened rows (median 3.39) -> HV not modelled. A5 and pH unverifiable.
- 03_train_models.py: 6 tasks x 6 models (baseline, Ridge, DT, RF, ET, GB), no tuning, seed 42; group hold-out 20% + grouped 5-fold CV (selection) + leave-one-family-out; permutation importance; shuffled-target check.
- Results: Sy<->Su CV R2 0.958, Bhn<-Su 0.967, A5 0.854, context-only 0.58-0.64; LOFO much weaker (A5/Bhn do not transfer). See reports/MODEL_EVALUATION_SUMMARY.md.
- Plot fix: first-pass label overlaps corrected after visual check.
- Reproducibility: full rerun of 02,03,04,06 gives identical results (max abs diff 2.8e-14). 05_verify.py: 30/30 checks pass.
- Not tested: Windows execution (built and run on Linux cloud workspace). XGBoost/SHAP not installed, not used. No ANN.

## 2026-12-05 - Milestone 3 (TOPSIS recommendation engine)
- New package src/mmn: data.py (1,552 records -> 1,299 unique alternatives by identical property vector; Sy spec limits = missing), topsis.py (pure numpy; refuses NaN; undefined score = n/a, never 0), recommend.py (family filter -> mandatory constraints -> complete-case check -> TOPSIS -> explanations), sensitivity.py (one-at-a-time sweep + seeded Dirichlet perturbation), labels.py (criteria, benefit/cost, disclosures, "Typical Property Estimate" constant).
- Design rules applied: constraints are a hard pre-filter and do not influence normalisation; missing constraint property = excluded (reason shown); missing ranking criterion = not ranked (never zero-filled); no predictions used in scoring; no cost/sustainability data; pH not selectable; Su/Sy min-vs-typical disclosure in every result.
- CLI: scripts/recommend_cli.py (flags, JSON request, interactive). Samples: reports/sample_recommendations/ (3 real-data scenarios).
- Tests: 51 unittest cases (hand-calculated TOPSIS, direction, weights, constraints incl. boundaries, missing values, duplicates, ties, single/identical candidates, sensitivity, real-data cross-checks against raw records). Mutation checks: zero-filling missing values -> 2 tests fail; exclusive constraint limits -> 3 tests fail.
- Windows hardening: explicit UTF-8 on all file I/O (06_write_reports.py would have failed on cp1252 for non-ASCII characters) and UTF-8 console output in CLI scripts. Not yet run on Windows.
- Full pipeline rerun: 30/30 verification checks, 51/51 tests; M2 metrics unchanged except floating-point noise.

## 2026-12-05 - Milestone 4 (FastAPI backend)
- Checkpoint: git tag m3-approved before any backend work. src/mmn (engine), the 6 pipeline scripts and tests/test_recommend.py are byte-identical to the M3 tag (git diff empty).
- New package src/mmn_api: config, state (one-time load of dataset, 6 models, metrics), schemas (Pydantic v2, extra fields forbidden, NaN/Inf rejected), routers (health, materials, properties, predict, recommend, compare, performance), services, main (app factory, CORS, access log, error handlers).
- Endpoints: GET /api/health, /api/materials, /api/materials/{id}, /api/properties, /api/model-performance; POST /api/predict, /api/recommend, /api/compare. /api/recommend calls mmn.recommend.recommend directly.
- Prediction rules: only the 6 validated tasks; target never an input (explicit 422); only task inputs accepted; E/Ro/mu default to the family median and are reported in defaulted_inputs (can be disabled); extrapolation, small-family, weak cross-family (from real leave-one-family-out results) and physical-plausibility warnings; context-only tasks labelled "Typical Property Estimate"; is_experimental_measurement always false; no prediction interval is claimed.
- Compare: null for missing values, no best/spread unless >=2 values, HB/HV never converted, share_of_max for charts.
- Bug found by tests and fixed: FastAPI's default 422 handler echoed NaN input and crashed JSON encoding (would have been a 500). Replaced with a handler reporting only loc/msg/type.
- Tests: tests/test_api.py, 63 tests (health incl. failure modes, listing/pagination/search/filters/sort, detail, properties, predict for all 6 tasks + 19 invalid cases, recommend vs engine equality + 19 invalid cases, compare, performance vs CSV files, CORS, 404/405/500, OpenAPI, UTF-8, any-working-directory, load-once). Mutation checks: zero-imputing compare values -> 3 failures; allowing target as input -> 2 failures (after making one assertion specific).
- Regression: 30/30 data/model checks, 51/51 engine tests, 114/114 total tests. Live uvicorn run on 127.0.0.1 with curl against every endpoint; real responses saved in docs/api_examples/.
- Windows: run_api.ps1 and docs written; NOT run on Windows. Measures: pathlib paths, explicit UTF-8, models retrained locally by run_all.ps1, /api/health warns when the scikit-learn version differs from the training version.
- Dependencies added: fastapi, uvicorn, pydantic, starlette, httpx (tests only).


## Milestone 5 - React frontend (2026-12-05/06)
- Stack: Vite 5, React 18, TypeScript (strict), Tailwind 3.4 with CSS-variable colour tokens (light/dark), Recharts 2.15, React Router 6, Vitest. Central API layer (`src/api`), base URL from `VITE_API_BASE_URL`.
- Built page by page: Dashboard, Explorer, Prediction Studio, Recommendation, Comparison, Explainable AI, About. No backend, ML or TOPSIS code was changed.
- Design decisions: dataset values (blue badge) vs model estimates (orange dashed card); missing = "no dataset value", never 0; family colours follow the family with marker shapes; health polled every 30 s and a banner shows degraded / unavailable / offline, repeating the API's scikit-learn warning verbatim.
- Bugs found by testing against the real API and fixed: (1) Prediction form allowed blank E/Ro/mu although the API requires them unless family defaults are allowed - form now blocks and explains; (2) R-squared chart axis showed float noise - fixed ticks; (3) Explorer detail panel overflowed the grid and the page scrolled sideways at 390 px - fixed with min-w-0; (4) two test-script mistakes (Playwright glob '?' is not literal; two Retry buttons on a page).
- Results: `npm run build` OK (tsc strict + vite); Vitest 20/20; Playwright 41/41 against the live API; backend 114/114 and 30/30 checks unchanged.
- Not done / limits: Windows untested; SHAP not used; chart text alternatives limited to adjacent tables; JS bundle is a single ~574 kB chunk (168 kB gzip) - not code-split.


## Milestone 6 - Integration testing and hardening (2026-12-06)
- Start: inspected MechMat_Nexus_M5.zip (no .git inside); created a Git repo in the cloud workspace with an "M5 baseline" commit; installed the pinned dependencies unchanged.
- Regression before any change: 30/30 checks, 114/114 backend tests, 20/20 frontend tests, build OK, 41/41 browser tests - identical to M5.
- New tests (no new features): tests_integration/test_live_api.py (26 live-API tests), frontend/tests-e2e/e2e_m6.cjs (65 browser tests incl. real degraded / missing-model / missing-dataset backends and a backend killed mid-session), tests_integration/make_variants.py + run_m6_browser.sh, frontend/src/api/cache.test.ts (3).
- Defects found and fixed: (1) dev server (npm run dev, the default of run_frontend.ps1) left pages on "loading" forever - shared cached request aborted by React StrictMode (cache.ts); (2) status banner always blamed scikit-learn, even for a missing model (StatusBanner.tsx); (3) run_all.ps1 ignored failing steps. Correction: the M5 log's "574 kB bundle" is wrong; measured 700.19 kB (196.68 kB gzip).
- Test-harness problems found in my own new tests and fixed (wrong family name, weak missing-model assertion, startup race, sweep loop stall, one flaky wait, over-broad route pattern) - listed in docs/TEST_REPORT.md.
- Added run_app.ps1 (starts API + frontend). All .ps1 scripts remain UNEXECUTED on Windows.
- Unchanged and verified byte-identical to M5: src/mmn, src/mmn_api, models/, data/, scripts/, tests/.
- Final results: 30/30, 114/114, 26/26, 23/23, build OK, 41/41, 65/65 (Linux only). Docs: README rewritten for M1-M5 app, ARCHITECTURE.md, TEST_REPORT.md, KNOWN_LIMITATIONS.md, GIT_LOG.txt.
