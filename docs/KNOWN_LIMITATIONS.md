# Known limitations (M6)

## Data and models
1. The dataset has **no chemical composition**. Predictions use property-to-property relationships and material family only.
2. **No ANN**: not justified by the available data. Models are scikit-learn tree/linear models; see `reports/MODEL_EVALUATION_SUMMARY.md`.
3. **SHAP is not installed**; the Explainable AI page uses permutation importance.
4. **Su and Sy** may be minimum-specified or typical values; the source does not say which.
5. **pH** is undocumented and excluded everywhere.
6. Some tasks are **context-only** (family/condition, no measured inputs) and are labelled "Typical Property Estimate".
7. Predictions are **model estimates, never experimental measurements**. Cross-family generalisation is limited (leave-one-family-out results are shown with each prediction).
8. **TOPSIS scores are relative to the shortlist**; they are not absolute quality scores.
9. Missing values are never filled or zeroed; materials missing a constrained/ranked property are excluded or shown as missing.
10. 51 suspect shear-modulus (G) values were set to missing and flagged (M2 decision); 8 Sy "maximum" rows are excluded from Sy training.

## Platform and testing
11. **Windows is NOT verified.** `run_all.ps1`, `run_api.ps1`, `run_frontend.ps1`, `run_app.ps1` were reviewed by reading only; they have never been executed (no PowerShell was available in the test environment, so they were not even syntax-parsed). Expect that a first Windows run may reveal path, execution-policy, port or `npm` issues.
12. All automated tests ran in **one Linux cloud environment, Chromium only** (Python 3.13, Node 22). Firefox, Safari, Edge and real phones were not tested; "mobile" means a 390 px Chromium viewport.
13. The browser "button sweep" is a smoke test: it clicks the enabled buttons it finds (Dashboard 0, Explorer 24 of 52, Prediction 0 of 1, Recommend 6 of 6, Comparison 1 of 7, Explain 0, About 0) and checks for uncaught errors; it does not prove every control does the right thing. Several workflows are covered by dedicated tests instead.
14. Accessibility was only spot-checked (labels, focus-visible, text alternatives next to charts); no screen-reader or full keyboard audit.
15. The "offline" and "degraded" tests use real servers, but the degraded state is produced by editing the registry of a throw-away copy (a different scikit-learn version was not actually installed).
16. No load/performance testing; the API is a single process with all data in memory.
17. The frontend JS bundle is one chunk of about 700 kB (197 kB gzip); not code-split. (The M5 log said 574 kB; the measured value at M6 is 700.19 kB.)
18. The API has no authentication; it is meant for local use (127.0.0.1) only.
