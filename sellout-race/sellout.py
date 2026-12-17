"""E-014: F fans fire at the last S seats at the same instant. Correct server (OVERSELL_BUG off, limiter off).

Usage: "<ticket-rush>/demo-api/.venv/Scripts/python.exe" sellout-race/sellout.py <out-dir> [--fans 200] [--runs 10] [--retries 0]

Harness: Python asyncio + httpx, one task per fan, one shared start asyncio.Event (the barrier).
Why asyncio: one process, one clock (perf_counter), so send and receive times are comparable across fans.
Setup per run: /admin/reset, pre-sell rows A-E (100 seats, reserve + order), leaving row F (20 seats) = the last seats.
Fan i picks its seat with random.Random(SEED + i) from the 20 last seats: same choices in every run (SEED=14).
Each fan sends one POST /reservations; a winner then pays (POST /orders). With --retries R a loser re-sends the same
seat up to R more times, 100 ms apart. No Idempotency-Key, no rate limiter.
Writes <out-dir>/run-NN.csv (one row per request) and prints a summary.
"""
import argparse
import asyncio
import csv
import os
import platform
import statistics
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
import random

import httpx

TR = Path(os.getenv("TICKET_RUSH", Path(__file__).resolve().parent.parent))  # default: this repo
_VENV = TR / "demo-api" / ".venv"
API_PY = _VENV / "Scripts" / "python.exe" if os.name == "nt" else _VENV / "bin" / "python"
PORT = os.getenv("PORT", "8000")
HOST = f"http://127.0.0.1:{PORT}"
SEED = 14
EVENT = 1
HOT = [f"F-{n}" for n in range(1, 21)]          # the last 20 seats of event 1 (120 seats)
PRESOLD = [f"{r}-{n}" for r in "ABCDE" for n in range(1, 21)]
RETRY_GAP = 0.1


def pct(values, p):
    """Nearest-rank percentile of raw values."""
    s = sorted(values)
    k = max(1, -(-len(s) * p // 100))
    return s[int(k) - 1]


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    n = len(xs)
    d2 = sum((a - b) ** 2 for a, b in zip(rx, ry))
    return 1 - 6 * d2 / (n * (n * n - 1))


async def presell(client):
    sem = asyncio.Semaphore(20)

    async def one(seat, i):
        async with sem:
            r = await client.post("/reservations", json={"event_id": EVENT, "seat_id": seat, "customer_id": f"pre-{i}"})
            assert r.status_code == 201, r.text
            o = await client.post("/orders", json={"reservation_id": r.json()["id"]})
            assert o.status_code == 201, o.text
    await asyncio.gather(*(one(s, i) for i, s in enumerate(PRESOLD)))


async def fan(i, client, start, t0, rows, retries):
    seat = random.Random(SEED + i).choice(HOT)
    cust = f"fan-{i:04d}"
    await start.wait()
    attempt = 0
    while True:
        sent = time.perf_counter() - t0[0]
        status, body, text = None, None, ""
        try:
            r = await client.post("/reservations", json={"event_id": EVENT, "seat_id": seat, "customer_id": cust})
            status = r.status_code
            body = r.json()
            text = body.get("error", "") if status != 201 else ""
        except httpx.TimeoutException:
            status, text = "timeout", "client_timeout"
        got = time.perf_counter() - t0[0]
        rows.append({"fan": i, "attempt": attempt, "kind": "reserve", "seat": seat, "sent_s": sent, "done_s": got,
                     "latency_ms": (got - sent) * 1000, "status": status, "error": text,
                     "server_time": body["expires_at"] if status == 201 else ""})
        if status == 201:
            sent = time.perf_counter() - t0[0]
            o = await client.post("/orders", json={"reservation_id": body["id"]})
            got = time.perf_counter() - t0[0]
            rows.append({"fan": i, "attempt": attempt, "kind": "order", "seat": seat, "sent_s": sent, "done_s": got,
                         "latency_ms": (got - sent) * 1000, "status": o.status_code, "error": "", "server_time": ""})
            return
        if attempt >= retries:
            return
        attempt += 1
        await asyncio.sleep(RETRY_GAP)


async def one_run(fans, retries):
    async with httpx.AsyncClient(base_url=HOST, timeout=30,
                                 limits=httpx.Limits(max_connections=fans + 20, max_keepalive_connections=fans + 20)) as client:
        r = await client.post("/admin/reset")
        assert r.status_code == 200
        await presell(client)
        await asyncio.gather(*(client.get("/health") for _ in range(fans)))   # warm connections: the race excludes TCP setup
        rows, start, t0 = [], asyncio.Event(), [0.0]
        tasks = [asyncio.create_task(fan(i, client, start, t0, rows, retries)) for i in range(fans)]
        await asyncio.sleep(0.5)
        t0[0] = time.perf_counter()
        start.set()
        await asyncio.gather(*tasks)
        rep = (await client.get("/admin/report")).json()["events"][0]
    return rows, rep


def analyse(rows, rep, fans):
    res = [r for r in rows if r["kind"] == "reserve"]
    first = [r for r in res if r["attempt"] == 0]
    wins = sorted((r for r in res if r["status"] == 201), key=lambda r: datetime.fromisoformat(r["server_time"].replace("Z", "+00:00")))
    send_pos = {r["fan"]: p + 1 for p, r in enumerate(sorted(first, key=lambda r: r["sent_s"]))}
    first_sender_wins = 0
    for seat in HOT:
        contenders = [r for r in first if r["seat"] == seat]
        fastest = min(contenders, key=lambda r: r["sent_s"])["fan"]
        winner = next(r["fan"] for r in wins if r["seat"] == seat)
        first_sender_wins += fastest == winner
    rho = spearman([send_pos[r["fan"]] for r in wins], list(range(1, len(wins) + 1)))
    orders = [r for r in rows if r["kind"] == "order"]
    return {
        "reserve_requests": len(res), "order_requests": len(orders), "wins": len(wins),
        "orders_ok": sum(r["status"] == 201 for r in orders),
        "first_sender_won_seat": first_sender_wins, "spearman_sendpos_vs_winrank": rho,
        "winner_fan_ids_in_win_order": [r["fan"] for r in wins],
        "fan0_send_pos": send_pos[0], "winner_send_positions": [send_pos[r["fan"]] for r in wins],
        "t_last_hold_s": max(r["done_s"] for r in wins), "t_last_order_s": max(r["done_s"] for r in orders),
        "report": rep,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--fans", type=int, default=200)
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--retries", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "ADMIN_ENABLED": "true", "OVERSELL_BUG": "false", "RATE_LIMIT": "off", "PYTHONUNBUFFERED": "1"}
    print(f"python={platform.python_version()} httpx={httpx.__version__} fans={a.fans} seats=20 runs={a.runs} retries={a.retries} seed={SEED}", flush=True)
    with open(out / "server.log", "w") as log:
        server = subprocess.Popen([str(API_PY), "-m", "uvicorn", "app.main:app", "--port", PORT, "--log-level", "warning"],
                                  cwd=TR / "demo-api", env=env, stdout=log, stderr=log)
        try:
            for _ in range(100):
                try:
                    h = urllib.request.urlopen(f"{HOST}/health", timeout=1).read().decode()
                    break
                except Exception:
                    time.sleep(0.2)
            print("health:", h, flush=True)
            pooled_lat, pooled_loser, all_summ = [], [], []
            for n in range(1, a.runs + 1):
                rows, rep = asyncio.run(one_run(a.fans, a.retries))
                s = analyse(rows, rep, a.fans)
                all_summ.append(s)
                with open(out / f"run-{n:02d}.csv", "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                    w.writeheader()
                    w.writerows(rows)
                first = [r for r in rows if r["kind"] == "reserve" and r["attempt"] == 0]
                lat = [r["latency_ms"] for r in first]
                losers = [r["latency_ms"] for r in first if r["status"] != 201]
                pooled_lat += lat
                pooled_loser += losers
                mix = {}
                for r in rows:
                    if r["kind"] == "reserve":
                        k = f'{r["status"]} {r["error"]}'.strip()
                        mix[k] = mix.get(k, 0) + 1
                print(f"run {n:02d}: requests={s['reserve_requests']}+{s['order_requests']}pay wins={s['wins']} "
                      f"sold={rep['unique_seats_sold']}/{rep['capacity']} dup={rep['duplicate_sales']} orders={rep['orders_confirmed']} "
                      f"t_last_hold={s['t_last_hold_s']*1000:.0f}ms t_last_order={s['t_last_order_s']*1000:.0f}ms "
                      f"first_sender_won={s['first_sender_won_seat']}/20 rho={s['spearman_sendpos_vs_winrank']:.2f} "
                      f"fan0_sendpos={s['fan0_send_pos']} "
                      f"avg={statistics.mean(lat):.0f} p50={pct(lat,50):.0f} p99={pct(lat,99):.0f} max={max(lat):.0f}ms "
                      f"loser_p50={pct(losers,50):.0f} loser_p99={pct(losers,99):.0f} mix={mix}", flush=True)
            fs = [s["first_sender_won_seat"] for s in all_summ]
            tl = [s["t_last_hold_s"] * 1000 for s in all_summ]
            print(f"POOLED first attempts n={len(pooled_lat)}: avg={statistics.mean(pooled_lat):.0f} p50={pct(pooled_lat,50):.0f} "
                  f"p95={pct(pooled_lat,95):.0f} p99={pct(pooled_lat,99):.0f} max={max(pooled_lat):.0f} ms")
            print(f"POOLED losers n={len(pooled_loser)}: avg={statistics.mean(pooled_loser):.0f} p50={pct(pooled_loser,50):.0f} "
                  f"p99={pct(pooled_loser,99):.0f} max={max(pooled_loser):.0f} ms")
            print(f"first sender won the seat: per run {fs} -> min {min(fs)} max {max(fs)} of 20 (total {sum(fs)} of {20*len(fs)})")
            print(f"time to last hold ms: min {min(tl):.0f} median {statistics.median(tl):.0f} max {max(tl):.0f}")
            rhos = [s["spearman_sendpos_vs_winrank"] for s in all_summ]
            print(f"spearman send position vs win rank: min {min(rhos):.2f} max {max(rhos):.2f}")
            print("fan 0 won in", sum(0 in s["winner_fan_ids_in_win_order"] for s in all_summ), "of", len(all_summ), "runs")
        finally:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    main()
