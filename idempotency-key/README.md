# idempotency-key: I Added an Idempotency Key. It Didn't Work.

The retry-storm fans (video 7) again, now sending an `Idempotency-Key`. Then three ways the key still
fails: same key with a different request, same key twice at the same moment, keys that never expire.

## The server side (in `demo-api/`, on top of video 8)
`app/idempotency.py` adds `Idempotency-Key` to `POST /reservations` and `POST /orders`.
Contract (the "correct" build): same key + same request = the first answer is replayed
(`Idempotent-Replayed: true`); same key + other request = **422** `idempotency_key_reused`;
same key while the first is still running = **409** `idempotency_in_progress`; keys expire after
`IDEMP_TTL_SECONDS`. A failed request releases its key. Implementations differ on 409 vs 422 and on
how to answer an in-flight duplicate; this is the choice made here.

Toggles (all default to the correct behaviour except the TTL, 0 = never expires):
`IDEMP_NO_LOCK=true` (look up, work, then store: no atomic claim), `IDEMP_NO_FINGERPRINT=true`
(ignore the payload on key reuse), `IDEMP_TTL_SECONDS=N`. The "naive" build is all three at once.
`/admin/report` gets `orders_by_idempotency_key`, `duplicate_orders_same_key`,
`reservations_by_idempotency_key`, `duplicate_reservations_same_key`, `idempotency_keys_stored`.

## Versions (2026-11-23)
Python 3.12.6 (ticket-rush `demo-api/.venv`), httpx 0.28.1, FastAPI 0.143.0, uvicorn 0.54.0,
pydantic 2.14.1, pytest 9.1.1. Windows 11.

## Run
```bash
# needs ticket-rush at TICKET_RUSH_DIR (default: the parent of this folder) with its venv installed.
# go.py runs a script with the ticket-rush venv python, so no extra install is needed.
python run_demo.py naive correct                 # E-007 rerun with keys: 100 fans, 20% dropped, seed 42
python summarize.py results/keyed-naive.json results/keyed-correct.json
python go.py scenarios.py happy    naive correct # same key + same request twice
python go.py scenarios.py mismatch naive correct # same key, other seat
python go.py scenarios.py race     naive correct # 10 requests at once, one key
python go.py scenarios.py slow     naive correct # slow, not dropped: retry arrives mid-flight
python go.py scenarios.py ttl      naive correct # stored keys after a run (takes about 25 s)
python go.py scenarios.py late     correct       # a retry after the key expired
python go.py run_tests.py naive correct          # the three contract tests (test_contract.py)
```
Server tests: `demo-api/tests/test_idempotency.py`.

## What is seeded and what is not
Seeded: dropped writes (`DROP_SEED=42`), fan seats, backoff jitter. Not seeded: ids, timestamps, latencies.
The `slow` scenario on the naive build depends on timing: across two runs, 20 and 18 of 20 fans were
told "failed". `happy`, `mismatch` and `race` were run twice with identical counts; `ttl` twice (the first trial used other
sizes); `late`, `run_tests` (twice, same pass/fail) and the keyed 100-fan rerun are single or repeat runs noted in `team/work/E-009/demo.md`.
Note: the response-drop toggle also drops *replayed* answers, so a fan can lose a replay too.

`results/` holds the raw output behind every number in the episode. No secrets, all fictional.
