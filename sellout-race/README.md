# sellout-race: who wins the last seats?

The video 14 demo. 200 fans fire at the last 20 seats of event 1 at the same instant. The server is the correct one: `OVERSELL_BUG` off, rate limiter off, no `Idempotency-Key`.

## What `sellout.py` does
- Starts the ticket-rush API from `../demo-api` with its own venv.
- Per run: `/admin/reset`, pre-sells rows A-E (100 of 120 seats, reserve + order), so row F (20 seats) is left.
- Warms 200 connections, then releases all fans with one shared `asyncio.Event`.
- Each fan sends one `POST /reservations`, and a winner then pays (`POST /orders`). With `--retries N` a loser re-sends the same seat up to N more times, 100 ms apart.
- Logs every request to `run-NN.csv` and reads `/admin/report` (sold, oversold, duplicate sales) after each run.

## Run
From the repo root, with the `demo-api` venv (it already has httpx):

```bash
# Windows
"demo-api/.venv/Scripts/python.exe" sellout-race/sellout.py sellout-race/results/main --runs 10
"demo-api/.venv/Scripts/python.exe" sellout-race/sellout.py sellout-race/results/retry --runs 10 --retries 3

# macOS / Linux
demo-api/.venv/bin/python sellout-race/sellout.py sellout-race/results/main --runs 10
```

Options: `--fans` (200), `--runs` (10), `--retries` (0). Port via env `PORT` (8000). `TICKET_RUSH` overrides the repo path.

## Results in this folder
- `results/main/`: the 10 runs shown in the video, one request per fan.
- `results/retry/`: 10 runs where losers retry up to 3 times.

Columns: `fan, attempt, seat, sent_s, done_s, latency_ms, status, error, server_time`.

Measured 2026-12-17 on Windows 11, Python 3.12.6, httpx 0.28.1, FastAPI 0.143.0, uvicorn 0.54.0. Your timings will differ.

## What is fixed and what is random
Fixed: fan count, seat set, each fan's seat (`random.Random(14 + fan_id)`), task start order.
Not fixed: all timings, which request the server handles first, and so the winners and the losers' wait times.

Harness caveat: asyncio wakes tasks in creation order, so fan 0 is always the first sender. "Send order" is the client's send time, not the server's arrival time.
