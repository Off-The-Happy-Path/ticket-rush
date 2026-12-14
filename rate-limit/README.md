# rate-limit: a token bucket in front of the ticket sale

The limiter is `demo-api/app/ratelimit.py`. It guards `POST /reservations` only and is off by default.

| Variable | Default | Meaning |
|---|---|---|
| `RATE_LIMIT` | `off` | `on` to limit |
| `RATE_LIMIT_RPS` | `2` | tokens per second, per client |
| `RATE_LIMIT_BURST` | `5` | bucket size |
| `RATE_LIMIT_KEY` | `ip` | `ip` or `api_key` (`X-Api-Key` header) |

Over the limit: `429` with `Retry-After` in whole seconds, rounded up. Buckets live in one process's memory
and are never evicted. A cluster would need shared state.

## Run

Needs the `demo-api/.venv` and `load-tests/.venv` virtual environments, and port 8000 free.
The scripts start and stop the API themselves. From the repo root, with the demo-api Python:

```
python rate-limit/show_429.py               # one client, six requests, one 429
python rate-limit/retry_429.py              # 20 fans on one IP: wait Retry-After, or retry at once
python rate-limit/run.py off on             # the 500-fan sale, limiter off and on, 3 runs each
python rate-limit/run.py off-bot on-bot     # the same with one aggressive client
python rate-limit/summarize.py              # median (min-max) table of every cell run so far
```

All cell names are in `CELLS` in `run.py`. Each run takes about 40 seconds.

## What is simulated

- Every fan and the aggressive client run on one machine. IPs are faked with `X-Forwarded-For`, which the
  limiter trusts here. A real server should trust it only from its own proxy.
- The "shared IP" group is 20 fans sending the same `X-Forwarded-For`.
- The aggressive client (`bot.py`) is 20 parallel loops with no think time.
- Seat choice and think time are random (no seed), so ticket counts differ between runs.
- From about 1000 users Locust itself runs out of CPU, so `cap-1000` and `cap-2000` do not measure the API's limit.

Tested with Python 3.12.6, FastAPI 0.143.0, uvicorn 0.54.0, httpx 0.28.1, Locust 2.46.6, Windows 11.
