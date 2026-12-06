"""Run the CI smoke scenario on this PC: start the API, wait for /health, Locust headless, gate, stop.

Usage (one command, from anywhere):
  "<ticket-rush>/demo-api/.venv/Scripts/python.exe" load-tests/smoke_local.py <out-dir> [--bug]

Mirrors .github/workflows/load-smoke.yml step by step. The API runs from the demo-api
venv and Locust from the load-tests venv, so no install happens here.
"""
import os
import platform
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_PY = ROOT / "demo-api" / ".venv" / "Scripts" / "python.exe"
LOCUST_PY = ROOT / "load-tests" / ".venv" / "Scripts" / "python.exe"
PORT = os.getenv("PORT", "8000")
HOST = f"http://127.0.0.1:{PORT}"
USERS, SPAWN, RUN_TIME = os.getenv("USERS", "50"), os.getenv("SPAWN", "10"), os.getenv("RUN_TIME", "60s")
MAX_FAILURE_PCT = os.getenv("MAX_FAILURE_PCT", "5")

out = Path(sys.argv[1])
bug = "--bug" in sys.argv[2:]
out.mkdir(parents=True, exist_ok=True)

env = {**os.environ, "ADMIN_ENABLED": "true", "OVERSELL_BUG": "true" if bug else "false", "PYTHONUNBUFFERED": "1"}
print(f"python={platform.python_version()} users={USERS} spawn={SPAWN} run_time={RUN_TIME} oversell_bug={bug}", flush=True)

with open(out / "server.log", "w") as log:
    server = subprocess.Popen([str(API_PY), "-m", "uvicorn", "app.main:app", "--port", PORT, "--log-level", "warning"],
                              cwd=ROOT / "demo-api", env=env, stdout=log, stderr=log)
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(f"{HOST}/health", timeout=1)
                break
            except Exception:
                time.sleep(0.2)
        started = time.time()
        locust = subprocess.run(
            [str(LOCUST_PY), "-m", "locust", "-f", "ticket_rush.py", "--headless", "-u", USERS, "-r", SPAWN,
             "--run-time", RUN_TIME, "--csv", str(out / "results"), "--host", HOST],
            cwd=ROOT / "load-tests", env=env)
        print(f"locust_exit_code={locust.returncode} wall_seconds={time.time() - started:.1f}", flush=True)
        gate = subprocess.run([str(LOCUST_PY), "ci_gate.py", str(out / "results_stats.csv"), HOST, MAX_FAILURE_PCT],
                              cwd=ROOT / "load-tests")
        print(f"gate_exit_code={gate.returncode}", flush=True)
    finally:
        server.terminate()
        server.wait()
