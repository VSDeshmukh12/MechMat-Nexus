# MechMat Nexus - Milestone 6 Test Report

Date: 2026-12-06. Environment: Linux cloud container, Python 3.13.18, Node 22.23.5, headless Chromium (Playwright). Dependency versions are exactly those pinned in `requirements.txt` / `frontend/package-lock.json` (nothing changed to make tests pass). Raw outputs of the final run are in `reports/m6_test_logs/`.

## 1. Executed (actually run) - final run
| # | Test set | Command | Result | Log |
|---|---|---|---|---|
| 1 | Data/model verification | `python scripts\05_verify.py` | **30 / 30** | 01 |
| 2 | Backend + engine unit tests | `python -m unittest discover -s tests` | **114 / 114** (same as M5) | 02 |
| 3 | Live-API integration (NEW) | `python tests_integration\test_live_api.py` (API running) | **26 / 26** | 03 |
| 4 | Frontend unit tests | `npm test` | **23 / 23** (20 from M5 + 3 new) | 04 |
| 5 | Frontend production build | `npm run build` | passed (tsc strict + vite) | 05 |
| 6 | Browser suite from M5 | `node tests-e2e\e2e.cjs` | **41 / 41** | 06 |
| 7 | Browser suite from M6 (NEW) | `bash tests_integration/run_m6_browser.sh` | **65 / 65** | 07 |

Regression: tests 1, 2, 4(20 old), 6 reproduce the M5 numbers exactly. The protected code and data (`src/mmn`, `src/mmn_api`, `models/`, `data/`, `scripts/`, `tests/`) are byte-identical to the M5 baseline (`git diff` empty).
Browser suites 6 and 7 were also run against the Vite **dev server** (what `run_frontend.ps1` starts by default): 6 passed 41/41 (three consecutive runs after fixes), 7 passed 65/65 (one run).

## 2. What the new tests cover
- **Live API (26):** health, CORS (allowed and foreign origin), 404/405; 1,299 unique materials; missing values are `null`, never 0; search/filter/sort/paging; invalid query parameters; predict (valid, context-only label, 12 invalid bodies, NaN/Infinity, malformed JSON, no zero-fill); recommend (documented example, constraints honoured, impossible constraints, constraint on a missing property, 12 invalid bodies, all example request files); compare (missing stays null, invalid ids); no stack traces on garbage input; repeatable predictions.
- **Browser, real API (65):** all 7 sidebar links, active state, unknown route, Back/Forward, deep-link reload; compare selection kept across pages; missing HV shown as "no dataset value" not 0; button smoke sweep on every page; double-click submit; slow API (2.5 s) loading state; **real degraded** server, **real missing-model** server, **real missing-dataset (503)** server, **backend killed while the page is open** then restarted (offline banner with start instruction, recovery); 390 px mobile menu to every page, no sideways scroll; dark-mode persistence; no uncaught page/console errors.
- Failure modes are produced by real throw-away copies of the backend (`tests_integration/make_variants.py`); the project itself is never modified.

## 3. Defects found and fixed (all minimal)
1. **Dev-server pages stuck on "loading"** (found by running the M5 browser suite against `npm run dev`): the shared request cache was bound to the first caller's AbortSignal; React StrictMode unmounts immediately, aborting it, and the second caller inherited the abort. Not visible in the production build. Fix in `frontend/src/api/cache.ts`; regression test `cache.test.ts` fails without the fix and passes with it.
2. **Misleading degraded banner:** a server with a missing model file showed "Installed scikit-learn..." text. `StatusBanner.tsx` now names the missing models (or the version mismatch, or missing metrics) as appropriate.
3. **`run_all.ps1`** continued after a failing step and printed "Done". Rewritten to stop at the first failure (**not executed on Windows**).
4. M5 documentation claimed a 574 kB bundle; measured 700.19 kB. Corrected.

## 4. Problems in the new test code itself (fixed, disclosed for transparency)
- First live-API run: 3 failures caused by my test using the wrong family name and duplicate ids; fixed in the tests, no app change.
- My first missing-model browser check passed only because it matched a dropdown label; strengthened (callout + disabled submit + banner text) after reviewing the screenshot. This exposed defect 2.
- Browser runner: one crash from a fixed 7 s wait for four backends to start (replaced by health polling), one multi-minute stall from a button-sweep loop waiting on removed buttons (loop fixed), and one flaky M5 check that read a result count after a fixed 900 ms sleep (now waits for the condition). Final runs listed above were clean; the earlier flaky runs are not hidden.
- The M5 suite's offline test used the pattern `**/api/**`, which also blocks Vite source files in dev mode; narrowed to the backend URL.

## 5. Reviewed but NOT executed
- `run_all.ps1`, `run_api.ps1`, `run_frontend.ps1`, `run_app.ps1`: read and reasoned about only. The Linux equivalents (uvicorn command, `npm ci`, `npm run dev`, `npm run build`, `npm run preview`) were executed.
- **Windows: not tested at all.** Fresh-ZIP extraction test: see section 6.

## 6. Fresh-extraction test of the M6 ZIP
MechMat_Nexus_M6.zip was extracted into an empty folder (183 files; no .git, node_modules, .venv or caches inside) and everything was installed from scratch with the pinned versions (Linux, Python 3.13, Node 22): `pip install -r requirements.txt` ok, `npm ci` ok; 30/30 checks; 114/114 backend tests; 23/23 frontend tests; build ok; API + preview started; 26/26 live-API tests; 41/41 and 65/65 browser tests. (The final documentation-only edit that recorded this section was made after this run; no code changed after it.)
**This is a Linux test. It says nothing about Windows.**

## 7. Not tested
Windows; browsers other than Chromium; real devices; screen readers; load; a genuinely different scikit-learn version (degraded state simulated by editing a copy's registry); the hand-written `.ps1` syntax.

## 8. Screenshots (`docs/screenshots/`, taken by the browser tests)
01-12 the seven pages, mobile, dark mode, simulated states (M5); 13 missing-data detail, 14 real degraded server, 15 real missing-model server, 16 real missing-dataset server, 17 real offline, 18 mobile prediction (M6). Note: the full-page mobile screenshot (18) shows the sticky header mid-image; that is a screenshot artefact, not a layout bug.
