"""E-007 rerun with Idempotency-Key on: 100 fans, 20% dropped responses, DROP_SEED=42.

  python run_demo.py naive correct
Writes results/keyed-<build>.json and results/server-keyed-<build>.log.
"""
import subprocess
import sys
from pathlib import Path

from server import PY, server

HERE = Path(__file__).parent


def run(build: str, pct: int = 20, seed: int = 42, fans: int = 100, per_attempt: bool = False) -> None:
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    name = f"{'idperattempt' if per_attempt else 'keyed'}-{build}"
    with server(build, out / f"server-{name}.log", DROP_RESPONSE_AFTER_COMMIT_PCT=pct, DROP_SEED=seed):
        subprocess.run([str(PY), str(HERE / "keyed_fans.py"), "--fans", str(fans), "--seed", str(seed),
                        "--out", str(out / f"{name}.json")] + (["--id-per-attempt"] if per_attempt else []),
                       check=True)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for b in args or ["naive", "correct"]:
        run(b, per_attempt="--id-per-attempt" in sys.argv)
