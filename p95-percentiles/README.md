# p95-percentiles: what your p95 chart isn't telling you

Four Locust workers each write every request to a CSV. `percentiles.py` then compares the average of the four per-worker p95s with the p95 of all requests pooled, and with Locust's own aggregated p95.

## Versions (run 2026-11-20)
Locust 2.46.6 (Python 3.12.6, pinned in ticket-rush `load-tests/requirements.txt`), demo-api on uvicorn 0.54.0 / FastAPI 0.143.0, analysis with Python 3.13.6 stdlib only. Windows 11, 8 logical CPUs, everything on one machine.

## Run (Git Bash)
```bash
./run.sh control     # four identical workers (30% buy flow, 70% browse)
./run.sh uneven      # w1-w3 only browse, w4 only buys (reserve + pay). Staged on purpose.
```
`TICKET_RUSH` overrides the repo path (default: the parent of this folder). Needs both venvs there (`load-tests/.venv`, `demo-api/.venv`).
Each run: API with `ADMIN_ENABLED=true HOLD_SECONDS=2`, 200 users, ramp 20 users/s, 60 s, 4 workers. Output lands in `results/<mode>/` (raw per-worker CSVs, Locust CSVs, `analysis.txt`).

## Files
- `locustfile.py`: one user class; the worker profile (`mixed|browse|buy`) comes from env; per-request log via `events.request`.
- `server_timed.py`: wraps the unchanged demo-api app and adds an `X-Handler-Ms` header (time inside the app).
- `percentiles.py`: nearest-rank percentiles (value at rank ceil(p*n)) per worker, naive, weighted, pooled, plus Locust's aggregate.
- `hand_example.py`: 20 requests from each of two workers, hand-checkable.

## What is random
Seeds are fixed (`SEED=8` plus worker number) for seat and endpoint choice, but timing is not: two runs give different numbers. `results/*-run1` and `results/control`, `results/uneven` are two independent runs of the same setup.
