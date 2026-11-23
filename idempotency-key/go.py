"""Run any script of this folder with the ticket-rush venv Python (it has httpx, fastapi, pytest).

  python go.py scenarios.py race naive correct
If you already have httpx installed (see requirements.txt), you can run the scripts directly.
"""
import subprocess
import sys
from pathlib import Path

from server import PY

HERE = Path(__file__).parent
sys.exit(subprocess.run([str(PY), str(HERE / sys.argv[1]), *sys.argv[2:]], cwd=HERE).returncode)
