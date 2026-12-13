"""Run the three checks against the ticket-rush code in your working tree, with the API started here.

Usage (from the repo root): demo-api/.venv/Scripts/python contract-checks/run_cell.py <out-dir> [--bug] [--strict]
(macOS/Linux: demo-api/.venv/bin/python)

Checks, in this order, each timed on its own:
  1. schema check   contract-checks/check_contract.py against the live API
  2. functional     pytest in demo-api/tests (in-process, it builds its own app)
  3. load smoke     load-tests/ticket_rush.py headless (USERS/SPAWN/RUN_TIME, default 50/10/60s) + ci_gate.py
--bug starts the API with OVERSELL_BUG=true. Writes server.log and per-check logs into <out-dir>.
"""
import csv
import json
import os
import platform
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TR = HERE.parent
VENV_PY = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
API_PY = TR.joinpath("demo-api", ".venv", *VENV_PY)
LOCUST_PY = TR.joinpath("load-tests", ".venv", *VENV_PY)
PORT = os.getenv("PORT", "8000")
HOST = f"http://127.0.0.1:{PORT}"
USERS, SPAWN, RUN_TIME = os.getenv("USERS", "50"), os.getenv("SPAWN", "10"), os.getenv("RUN_TIME", "60s")

out = Path(sys.argv[1]).resolve()  # absolute: Locust runs from load-tests/
bug = "--bug" in sys.argv[2:]
strict = ["--strict"] if "--strict" in sys.argv[2:] else []
out.mkdir(parents=True, exist_ok=True)
env = {**os.environ, "ADMIN_ENABLED": "true", "OVERSELL_BUG": "true" if bug else "false", "PYTHONUNBUFFERED": "1"}


def run(name, cmd, cwd):
    started = time.perf_counter()
    done = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    seconds = time.perf_counter() - started
    (out / f"{name}.log").write_text(done.stdout + done.stderr)
    return done, seconds


print(f"python={platform.python_version()} oversell_bug={bug} users={USERS} spawn={SPAWN} run_time={RUN_TIME}", flush=True)
with open(out / "server.log", "w") as log:
    server = subprocess.Popen([str(API_PY), "-m", "uvicorn", "app.main:app", "--port", PORT, "--log-level", "warning"],
                              cwd=TR / "demo-api", env=env, stdout=log, stderr=log)
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(f"{HOST}/health", timeout=1)
                break
            except Exception:
                time.sleep(0.2)

        with urllib.request.urlopen(f"{HOST}/openapi.json") as response:
            spec = json.load(response)
        print("openapi Reservation.required =", spec["components"]["schemas"]["Reservation"]["required"], flush=True)

        done, secs = run("schema", [str(API_PY), str(HERE / "check_contract.py"), HOST, *strict], HERE)
        print(f"--- schema check: exit={done.returncode} wall={secs:.2f}s\n{done.stdout.rstrip()}", flush=True)

        done, secs = run("pytest", [str(API_PY), "-m", "pytest", "-q", "-p", "no:cacheprovider"], TR / "demo-api")
        tail = [line for line in done.stdout.strip().splitlines() if line.strip()][-1:]
        print(f"--- functional suite (pytest): exit={done.returncode} wall={secs:.2f}s\n{tail[0] if tail else ''}", flush=True)

        done, secs = run("locust", [str(LOCUST_PY), "-m", "locust", "-f", "ticket_rush.py", "--headless", "-u", USERS,
                                    "-r", SPAWN, "--run-time", RUN_TIME, "--csv", str(out / "results"), "--host", HOST],
                         TR / "load-tests")
        exceptions = 0
        exc_file = out / "results_exceptions.csv"
        if exc_file.exists():
            with open(exc_file, newline="") as f:
                exceptions = sum(int(row["Count"]) for row in csv.DictReader(f))
        print(f"--- load smoke (locust): exit={done.returncode} wall={secs:.1f}s task_exceptions={exceptions}", flush=True)

        gate, gsecs = run("gate", [str(LOCUST_PY), "ci_gate.py", str(out / "results_stats.csv"), HOST, "5"], TR / "load-tests")
        print(f"--- ci gate: exit={gate.returncode}\n{gate.stdout.rstrip()}\n{gate.stderr.rstrip()}", flush=True)
    finally:
        server.terminate()
        server.wait()
