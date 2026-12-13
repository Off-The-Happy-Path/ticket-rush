# contract-checks (video 12)

A response-schema check, the functional suite and the Locust load test, run against the same deliberate breaks of the ticket-rush API.

## What's here

- `contract/*.json`: frozen JSON Schemas for `POST /reservations` 201, `GET /events/{id}/seats` 200 and the error body. Written by hand, never generated from `/openapi.json`.
- `check_contract.py`: calls the live API and validates status, content type and body. `--strict` adds `additionalProperties: false` to every object.
- `run_cell.py`: starts the API, runs the schema check, pytest and Locust plus `ci_gate.py`, and prints a summary.

The video shows these files under `demos/E-012/`. In this repo that folder is `contract-checks/`.

## Setup

Python 3.12. Run everything from the repo root. Windows paths are shown; on macOS/Linux use `bin/python` instead of `Scripts/python`.

```
python -m venv demo-api/.venv
demo-api/.venv/Scripts/python -m pip install -r demo-api/requirements-dev.txt -r contract-checks/requirements.txt
python -m venv load-tests/.venv
load-tests/.venv/Scripts/python -m pip install -r load-tests/requirements.txt
```

Tested with Python 3.12.6, jsonschema 4.26.0, pytest 9.1.1, Locust 2.46.6 on Windows 11.

## Run

```
demo-api/.venv/Scripts/python contract-checks/run_cell.py contract-checks/results/baseline
```

Port 8000 must be free (or set `PORT`). The load test takes 60 s (`USERS`, `SPAWN`, `RUN_TIME` default to 50, 10, 60s). Logs and Locust CSVs go to the folder you name.

To run only the schema check, start the API with `ADMIN_ENABLED=true` (the check resets the data first), then:

```
demo-api/.venv/Scripts/python contract-checks/check_contract.py http://127.0.0.1:8000
```

## The breaks

Each code change lives on its own branch. Those branches do not contain this folder, so don't switch to them: copy their API code into your working tree, run, then restore it.

```
git restore --source=origin/e-012-break-a-shape -- demo-api/app
demo-api/.venv/Scripts/python contract-checks/run_cell.py contract-checks/results/break-a1
git restore demo-api/app
```

| Break | How |
| --- | --- |
| A1: `expires_at` renamed to `hold_expires_at` (the load test never reads it) | `origin/e-012-break-a-shape` |
| A2: `id` sent as `reservation_id` (the load test reads it) | `origin/e-012-break-a-read-field` |
| Harmless extra optional field `hold_seconds` (run with and without `--strict`) | `origin/e-012-extra-field` |
| B: overselling, response shapes unchanged | no branch, add `--bug` (sets `OVERSELL_BUG=true`) |

## What is random

The Locust fans pick seats at random (no seed) and timings vary, so request counts, oversold seats and duplicate sales differ between runs. The schema check and pytest are deterministic.
