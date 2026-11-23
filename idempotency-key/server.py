"""Start ticket-rush with a named build, wait for /health, stop it afterwards.

Builds (all set explicitly, nothing is inherited from the shell):
  naive    IDEMP_NO_LOCK=true  IDEMP_NO_FINGERPRINT=true  IDEMP_TTL_SECONDS=0     (the tutorial version)
  correct  IDEMP_NO_LOCK=false IDEMP_NO_FINGERPRINT=false IDEMP_TTL_SECONDS=3600  (atomic claim, fingerprint, TTL)
Extra env (DROP_RESPONSE_AFTER_COMMIT_PCT, DB_LATENCY_MS, ...) is passed per run.
"""
import os
import subprocess
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

_PARENT = Path(__file__).resolve().parent.parent       # inside ticket-rush/idempotency-key/ this is ticket-rush
_DEFAULT = _PARENT if (_PARENT / "demo-api").exists() else Path("D:/YouTubue Channel/ticket-rush")
API = Path(os.getenv("TICKET_RUSH_DIR", str(_DEFAULT))) / "demo-api"
PY = API / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PORT = 8000

BUILDS = {
    "naive": {"IDEMP_NO_LOCK": "true", "IDEMP_NO_FINGERPRINT": "true", "IDEMP_TTL_SECONDS": "0"},
    "correct": {"IDEMP_NO_LOCK": "false", "IDEMP_NO_FINGERPRINT": "false", "IDEMP_TTL_SECONDS": "3600"},
}


@contextmanager
def server(build: str, log_path: Path | None = None, **extra: str):
    env = {**os.environ, "ADMIN_ENABLED": "true", "PYTHONUNBUFFERED": "1", **BUILDS[build],
           **{k: str(v) for k, v in extra.items()}}
    log = open(log_path, "w") if log_path else subprocess.DEVNULL
    proc = subprocess.Popen([str(PY), "-m", "uvicorn", "app.main:app", "--port", str(PORT),
                             "--log-level", "warning"], cwd=API, env=env, stderr=log, stdout=log)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1)
                break
            except Exception:
                time.sleep(0.2)
        yield f"http://127.0.0.1:{PORT}"
    finally:
        proc.terminate()
        proc.wait()
        if log_path:
            log.close()
