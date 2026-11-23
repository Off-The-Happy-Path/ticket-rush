"""Start ticket-rush as a build, run test_contract.py against it, stop it.

  python go.py run_tests.py naive correct
PAYMENT_LATENCY_MS=500 gives the concurrent test a real window in which the first request has not finished.
"""
import subprocess
import sys
from pathlib import Path

from server import server

HERE = Path(__file__).parent

if __name__ == "__main__":
    for build in sys.argv[1:] or ["naive", "correct"]:
        print(f"== test_contract.py against the {build} build", flush=True)
        with server(build, PAYMENT_LATENCY_MS=500):
            subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=line",
                            str(HERE / "test_contract.py")], cwd=HERE)
        print()
