#!/usr/bin/env bash
# Usage: ./run.sh control|uneven   (Git Bash). Needs TICKET_RUSH (repo path) and both venvs.
set -e
MODE=${1:?control|uneven}
HERE="$(cd "$(dirname "$0")" && pwd)"
TR=${TICKET_RUSH:-"$HERE/.."}
LOCUST="$TR/load-tests/.venv/Scripts/locust.exe"
UVICORN="$TR/demo-api/.venv/Scripts/uvicorn.exe"
RUN_DIR="$HERE/results/$MODE"; rm -rf "$RUN_DIR"; mkdir -p "$RUN_DIR"
export RUN_DIR SEED=8
if [ "$MODE" = control ]; then P=(mixed mixed mixed mixed); else P=(browse browse browse buy); fi

(cd "$TR/demo-api" && ADMIN_ENABLED=true HOLD_SECONDS=2 PYTHONPATH="$TR/demo-api;$HERE" \
  "$UVICORN" server_timed:app --app-dir "$HERE" --port 8000 --log-level warning) &
API=$!; sleep 4
cd "$HERE"
for i in 1 2 3 4; do
  WORKER_ID=w$i PROFILE=${P[$((i-1))]} "$LOCUST" -f locustfile.py --worker >"$RUN_DIR/w$i.log" 2>&1 &
done
"$LOCUST" -f locustfile.py --master --expect-workers 4 --headless -u 200 -r 20 --run-time 60s \
  --csv "$RUN_DIR/locust" --host http://127.0.0.1:8000 >"$RUN_DIR/master.log" 2>&1 || true
sleep 3; kill $API 2>/dev/null || true; taskkill //F //IM uvicorn.exe >/dev/null 2>&1 || true
python -I percentiles.py "$RUN_DIR" "$RUN_DIR/locust_stats.csv" | tee "$RUN_DIR/analysis.txt"
