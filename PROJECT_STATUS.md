# PROJECT STATUS (2026-12-06)
- M1 audit, M2 cleaning + ML, M3 TOPSIS engine, M4 FastAPI backend, M5 React frontend: DONE and approved.
- M6 integration testing + hardening: DONE (awaiting approval). Linux results: 30/30 data/model checks, 114/114 backend tests, 26/26 live-API tests, 23/23 frontend unit tests, build OK, 41/41 + 65/65 browser tests. 3 defects fixed (see docs/TEST_REPORT.md).
- NOT verified: running on Windows (run_all.ps1, run_api.ps1, run_frontend.ps1, run_app.ps1 have never been executed). Windows compatibility is NOT claimed.
- Not tested: browsers other than Chromium, real devices, screen readers, load.
- Open data questions: Su/Sy minimum vs typical (disclosed unknown); pH meaning (excluded).
- Next (only after approval): user runs the Windows steps in README and reports results.
