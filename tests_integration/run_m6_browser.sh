#!/usr/bin/env bash
# Runs the M6 browser test. Prereqs: healthy API on :8000, built frontend preview on :5173 (npm run build && npm run preview), Playwright installed.
# Starts the four throw-away backends (healthy copy, degraded, missing-model, no-dataset) on 8104/8101/8102/8103, runs the test, stops them.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; PY="${MMN_PY:-python3}"; V="${MMN_VARIANTS:-/tmp/mmn_variants}"
"$PY" "$ROOT/tests_integration/make_variants.py" "$V"
for spec in "normal 8104" "degraded 8101" "nomodel 8102" "nodata 8103"; do set -- $spec; (cd "$V/$1" && nohup "$PY" -m uvicorn mmn_api.main:app --app-dir src --host 127.0.0.1 --port "$2" >/dev/null 2>&1 &); done
for port in 8101 8102 8103 8104; do for i in $(seq 1 40); do curl -s --max-time 2 -o /dev/null "http://127.0.0.1:$port/api/health" && break; sleep 1; done; done
(cd "$ROOT/frontend" && MMN_VARIANTS="$V" MMN_PY="$PY" timeout 420 node tests-e2e/e2e_m6.cjs); rc=$?
for p in 8101 8102 8103 8104; do pkill -f "port $p" 2>/dev/null; done
exit $rc
