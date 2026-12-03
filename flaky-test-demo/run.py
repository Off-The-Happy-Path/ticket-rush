"""Run one suite N times, one `mvnw test` per run, against a ticket-rush it starts itself.

  python flaky-test-demo/run.py <baseline|retry|halffix|fixed> --first 1 --last 25
Server: HOLD_SECONDS=2, OVERSELL_BUG=false, ADMIN_ENABLED=true, port 8000.
Writes results/<suite>/builds.csv (one row per build), attempts.csv (one row per test attempt)
and logs/run-NN.log. --first 1 starts that suite's results from scratch.
"""
import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = Path(os.getenv("TICKET_RUSH_DIR", HERE.parent)) / "demo-api"
PY = API / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MVNW = HERE / ("mvnw.cmd" if os.name == "nt" else "mvnw")
HEALTH = "http://127.0.0.1:8000/health"


def healthy() -> bool:
    try:
        urllib.request.urlopen(HEALTH, timeout=1)
        return True
    except OSError:
        return False


def start_server(log) -> subprocess.Popen:
    if healthy():
        sys.exit("port 8000 already answers; stop that server first")
    env = {**os.environ, "ADMIN_ENABLED": "true", "OVERSELL_BUG": "false", "HOLD_SECONDS": "2",
           "DB_LATENCY_MS": "50", "PAYMENT_LATENCY_MS": "200", "DROP_RESPONSE_AFTER_COMMIT_PCT": "0"}
    proc = subprocess.Popen([str(PY), "-m", "uvicorn", "app.main:app", "--port", "8000", "--log-level", "warning"],
                            cwd=API, env=env, stdout=log, stderr=log)
    for _ in range(75):
        if healthy():
            return proc
        time.sleep(0.2)
    proc.terminate()
    sys.exit("ticket-rush did not start")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("suite", choices=["baseline", "retry", "halffix", "fixed"])
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=1)
    args = parser.parse_args()

    out = HERE / "results" / args.suite
    if args.first == 1 and out.exists():
        shutil.rmtree(out)
    (out / "logs").mkdir(parents=True, exist_ok=True)
    builds = out / "builds.csv"
    if not builds.exists():
        builds.write_text("run,exit_code,build,tests_run,failures,errors,skipped,wall_seconds\n")

    with open(out / "logs" / "server.log", "a") as server_log:
        server = start_server(server_log)
        try:
            for run in range(args.first, args.last + 1):
                cmd = [str(MVNW), "-B", "test", f"-Dsuite=suites/{args.suite}.xml", f"-Drun.id={run}",
                       f"-Dattempts.csv=results/{args.suite}/attempts.csv"]
                started = time.monotonic()
                done = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, errors="replace", timeout=180)
                wall = time.monotonic() - started
                (out / "logs" / f"run-{run:02}.log").write_text(done.stdout + done.stderr, errors="replace")
                totals = re.findall(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)", done.stdout)
                if not totals:
                    print(done.stdout[-3000:])
                    sys.exit(f"run {run}: no test summary (exit {done.returncode}), see the log")
                run_, failures, errors, skipped = totals[-1]
                build = "GREEN" if done.returncode == 0 else "RED"
                with open(builds, "a", newline="") as f:
                    csv.writer(f, lineterminator="\n").writerow(
                        [run, done.returncode, build, run_, failures, errors, skipped, f"{wall:.1f}"])
                print(f"{args.suite} run {run:2}: {build:5} tests={run_} failures={failures} "
                      f"skipped={skipped} ({wall:.1f}s)", flush=True)
        finally:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    main()
